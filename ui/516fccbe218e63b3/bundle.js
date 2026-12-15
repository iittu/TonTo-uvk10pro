import {sha} from './backup.js';

const encoder=new TextEncoder(), decoder=new TextDecoder('utf-8',{fatal:true});
const magic=encoder.encode('TONTO-K10\0\x01');
export const MAX_BUNDLE=512*1024;

export function encodeBundle(selection,main,components){
  const metadata=encoder.encode(JSON.stringify(selection));
  const segments=[main,...components.map(item=>item.data)];
  const headerSize=magic.length+4+metadata.length;
  const output=new Uint8Array(headerSize+segments.reduce((total,item)=>total+item.length,0));
  output.set(magic);
  new DataView(output.buffer).setUint32(magic.length,metadata.length,true);
  output.set(metadata,magic.length+4);
  let offset=headerSize;
  for(const segment of segments){output.set(segment,offset);offset+=segment.length;}
  return output;
}

export async function decodeBundle(buffer,catalog){
  const data=new Uint8Array(buffer);
  if(data.length<magic.length+4||data.length>MAX_BUNDLE||!magic.every((value,index)=>value===data[index]))
    throw Error('请选择由通透工作台生成的整包 BIN。');
  const metadataLength=new DataView(buffer).getUint32(magic.length,true);
  let offset=magic.length+4+metadataLength;
  if(!metadataLength||metadataLength>4096||offset>data.length)throw Error('整包清单长度无效。');
  const selection=JSON.parse(decoder.decode(data.subarray(magic.length+4,offset)));
  if(selection?.schema!==1||selection.commit!==catalog.commit)
    throw Error('此整包使用了其他构建版本，请用当前工作台重新生成。');
  const {features,apps}=selection;
  const ordered=items=>Array.isArray(items)&&items.every((item,index)=>typeof item==='string'&&(!index||items[index-1]<item));
  if(!ordered(features)||!ordered(apps)||apps.length>45||!features.every(id=>Object.hasOwn(catalog.features,id)))
    throw Error('整包选项无效。');
  const variant=catalog.variants[features.join(',')];
  const entries=apps.map(id=>catalog.apps.find(app=>app.id===id&&app.status!=='pending'));
  if(!variant||entries.some(item=>!item||item.deps.some(id=>!apps.includes(id))||(item.beam&&!features.includes('beam'))))
    throw Error('整包中的 App 依赖或主固件组合无效。');
  async function take(item){
    const content=data.subarray(offset,offset+item.bytes);offset+=item.bytes;
    if(content.length!==item.bytes||await sha(content)!==item.sha256)throw Error('整包文件 SHA-256 校验失败。');
    return content;
  }
  const main=await take(variant);
  const components=[];
  for(const item of [{...catalog.font,file:'K10Font.app',font:true},...entries])
    components.push({...item,data:await take(item)});
  if(offset!==data.length)throw Error('整包包含多余数据。');
  return {selection,main,components};
}
