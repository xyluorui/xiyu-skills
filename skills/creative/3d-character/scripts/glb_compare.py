"""Compare two static, embedded GLBs without importing or rewriting either one."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import struct


def check(value, message):
    if not value:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fingerprint(item):
    return sha(json.dumps(item, separators=(',', ':'), sort_keys=True, allow_nan=False).encode())


def get(seq, index):
    check(type(index) is int and 0 <= index < len(seq), 'GLB 引用越界')
    return seq[index]


def load(path):
    raw=path.read_bytes()
    check(len(raw)>=28 and struct.unpack_from('<4sII',raw)==(b'glTF',2,len(raw)), '需要 GLB 2.0')
    size,kind=struct.unpack_from('<I4s',raw,12)
    check(kind==b'JSON' and size+28<=len(raw), 'GLB JSON 块无效')
    g=json.loads(raw[20:20+size])
    length,kind=struct.unpack_from('<I4s',raw,20+size)
    check(kind==b'BIN\x00' and size+28+length==len(raw), '需要单个内嵌二进制块')
    check(len(g['buffers'])==1 and 'uri' not in g['buffers'][0], '不读取外部缓冲区')
    declared=g['buffers'][0]['byteLength']
    check(0<=length-declared<4, '二进制块长度不符')
    b=memoryview(raw)[28+size:28+size+declared]
    check(not (g.get('animations') or g.get('skins') or g.get('extensions')),
          '只比较静态 GLB。动画、蒙皮或顶层扩展请在相应工具中核对')
    for tag in g.get('extensionsUsed',[]):
        check(tag.startswith('KHR_materials_') or tag in ('KHR_texture_transform','KHR_mesh_quantization'),
              f'未支持扩展 {tag}')

    def block(i):
        v=get(g['bufferViews'],i)
        start,length=v.get('byteOffset',0),v['byteLength']
        check(v['buffer']==0 and not v.get('extensions') and 0<=start<start+length<=len(b),
              '不支持压缩或越界缓冲视图')
        return b[start:start+length],v.get('byteStride')

    def accessor(i):
        a=get(g['accessors'],i)
        check(not a.get('sparse') and 'bufferView' in a and not a.get('extensions'),
              '请导出无稀疏访问器的普通网格')
        fmt={5120:'b',5121:'B',5122:'h',5123:'H',5125:'I',5126:'f'}.get(a['componentType'])
        n={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}.get(a['type'])
        check(fmt and n, '不支持的顶点属性')
        v,stride=block(a['bufferView'])
        start,count=a.get('byteOffset',0),a['count']
        w=struct.calcsize('<'+fmt)*n
        stride=w if stride is None else stride
        check(stride>=w and count>0 and start>=0 and start+(count-1)*stride+w<=len(v),
              '顶点属性长度或步幅无效')
        view=v[start:start+count*stride]
        if stride!=w:
            view=memoryview(b''.join(view[j*stride:j*stride+w] for j in range(count)))
        if fmt=='f':
            check(all(math.isfinite(x) for x, in struct.iter_unpack('<f',view)), '顶点属性含有非有限值')
        return (fmt,n,bool(a.get('normalized'))),view,w,count

    images=[]
    for item in g.get('images',[]):
        check('uri' not in item and 'bufferView' in item,'需要内嵌贴图，外部资源未比较')
        images.append(dict(mime=item.get('mimeType'), sha256=sha(block(item['bufferView'])[0])))
    resources={k:fingerprint(g.get(k,[])) for k in ['materials','textures','samplers']}
    resources['images']=fingerprint(images)
    transforms=fingerprint(dict(active=g.get('scene'),scenes=g.get('scenes'),
        nodes=[{k:v for k,v in n.items() if k not in ('mesh','extras','camera')} for n in g['nodes']]))
    parts={}
    for node in g['nodes']:
        check(not (node.get('extensions') or 'skin' in node or node.get('weights')),
              '不比较实例扩展、蒙皮或变形权重')
        if 'mesh' not in node:
            continue
        mesh=get(g['meshes'],node['mesh'])
        check(not (mesh.get('weights') or mesh.get('extensions')), '网格有权重或扩展')
        name=node.get('name')
        check(name and name not in parts,'每个网格节点需要唯一名称')
        parts[name]=[]
        check(mesh['primitives'], '网格没有图元')
        for prim in mesh['primitives']:
            check(prim.get('mode',4)==4 and not prim.get('targets') and not prim.get('extensions'),
                  '只接受未压缩的静态三角面')
            check('POSITION' in prim['attributes'], '缺少 POSITION')
            if 'indices' in prim:
                typ,buf,_,count=accessor(prim['indices'])
                check(typ[0] in ('B','H','I') and typ[1:]==(1,False),'索引格式无效')
                idx=[n for n, in struct.iter_unpack('<'+typ[0],buf)]
            else:
                count=get(g['accessors'],prim['attributes']['POSITION'])['count']
                idx=range(count)
            check(count>0 and count%3==0,'三角面的角数需要为 3 的倍数')
            maximum=max(idx)
            if 'material' in prim:
                get(g['materials'],prim['material'])
            result={'triangles':count//3, 'material':prim.get('material')}
            length=None
            for attr,source in sorted(prim['attributes'].items()):
                fmt,buf,w,n=accessor(source)
                check(maximum<n and (length is None or length==n), '索引超出顶点集或属性长度不符')
                length=n
                # Only expand one chunk at a time. Preserve winding and triangle order.
                h=hashlib.sha256(repr(fmt).encode())
                for start in range(0,count,8192):
                    h.update(b''.join(buf[i*w:i*w+w] for i in idx[start:start+8192]))
                result[attr]=h.hexdigest()
            parts[name].append(result)
    check(parts,'没有可比较的网格节点')
    meta=dict(file=path.name, sha256=sha(raw), resources=resources, node_graph=transforms,
              images=images, meshes=len(parts), triangles=sum(p['triangles'] for ps in parts.values() for p in ps))
    return meta,parts


def compare(before,current):
    a,old=load(before)
    b,new=load(current)
    changes={}
    for name in sorted(old.keys() & new.keys()):
        prev,now=old[name],new[name]
        if len(prev)!=len(now):
            changes[name]=['primitive_count']
            continue
        fields=sorted({k for x,y in zip(prev,now) for k in x.keys()|y.keys() if x.get(k)!=y.get(k)})
        if fields:
            changes[name]=fields
    equal=a['sha256']==b['sha256']
    streams=old==new
    graph=a['node_graph']==b['node_graph']
    resources=[k for k,v in a['resources'].items() if b['resources'][k]!=v]
    positions=[k for k,d in changes.items() if any(x in d for x in ('POSITION','primitive_count','triangles'))]
    uv_only=[k for k,d in changes.items() if all(x.startswith('TEXCOORD_') for x in d)]
    return dict(before=a,current=b,same_bytes=equal,same_corner_streams=streams,same_node_graph=graph,
                local_position_changes=positions, uv_only=uv_only,
                same_static_inputs=streams and graph and not resources,changed_resources=resources,
                added=sorted(new.keys()-old.keys()),removed=sorted(old.keys()-new.keys()),changed=changes)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('before',type=Path)
    ap.add_argument('current',type=Path)
    ap.add_argument('--out',type=Path,required=True)
    args=ap.parse_args()
    check(not args.out.exists(),'请另选新报告路径')
    result=compare(args.before,args.current)
    args.out.parent.mkdir(exist_ok=True,parents=True)
    with args.out.open('x',encoding='utf-8') as f:
        json.dump(result,f,indent=2,ensure_ascii=False)
    print('字节一致',result['same_bytes'],'静态输入一致',result['same_static_inputs'],'变动件',len(result['changed']))


if __name__=='__main__':
    main()
