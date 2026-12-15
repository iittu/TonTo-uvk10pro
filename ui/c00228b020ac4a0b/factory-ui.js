import {occupied,setActivity} from './activity.js';
import {FACTORY_PACKAGE_SIZE,FACTORY_VERSION,unpackFactoryFirmware} from './factory.js';
import {choose,flashFactoryFirmware} from './radio.js';

const $=id=>document.getElementById(id);
const input=$('factoryFile'),start=$('restoreFactory');
const dialog=$('factoryConfirm'),status=$('factoryStatus'),progress=$('factoryProgress');
let container=null, writing=false;

function render(){
  input.disabled=occupied();
  start.disabled=occupied()||!container||!navigator.serial;
}
document.addEventListener('studio-activity',render);
render();

input.onchange=async()=>{
  if(occupied())return;
  const file=input.files[0];
  input.value='';
  if(!file)return;
  setActivity('校验原厂固件');
  container=null;
  progress.hidden=true;
  $('factoryFileName').textContent=file.name;
  status.textContent='正在核对原厂升级包…';
  try{
    if(file.size!==FACTORY_PACKAGE_SIZE)throw Error('文件大小不符，请选择原厂 8.01.49 的升级 BIN。');
    const contents=new Uint8Array(await file.arrayBuffer());
    await unpackFactoryFirmware(contents);
    container=contents;
    status.textContent='泉盛原厂 '+FACTORY_VERSION+' 已校验'+(navigator.serial?'。':'。刷写请使用桌面 Chrome 或 Edge。');
  }catch(error){
    status.textContent=error.message;
  }finally{
    setActivity(null);
  }
};

start.onclick=()=>dialog.showModal();
$('startFactory').onclick=async event=>{
  event.preventDefault();
  dialog.close();
  if(!container||occupied())return;
  setActivity('恢复原厂固件');
  progress.hidden=true;
  status.textContent='请选择 DFU 模式的 K10 Pro USB 端口。';
  try{
    const port=await choose(1);
    writing=true;
    progress.value=0;
    progress.hidden=false;
    await flashFactoryFirmware(port,container,(message,value)=>{
      status.textContent=message;
      progress.value=value;
    });
    status.textContent='原厂主固件所有页均已确认。请正常开机并查看设备版本。';
  }catch(error){
    status.textContent=error.name==='NotFoundError'?'已取消选择端口。':'恢复未完成 · '+error.message;
  }finally{
    writing=false;
    setActivity(null);
  }
};

addEventListener('beforeunload',event=>{
  if(writing){event.preventDefault();event.returnValue='';}
});
