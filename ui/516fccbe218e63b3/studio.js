import {choose,installedApps,removeApp} from './radio.js';
import {SECTOR,LIMIT,CAL,uncovered,readBackup,calibrationInfo,compare,sha} from './backup.js';
import {occupied,setActivity} from './activity.js';
import './factory-ui.js';

const $=id=>document.getElementById(id);
let run=null,result=null,inspection=0,screenRequest=0;
$('uncovered').textContent=uncovered+'。';
const pages={firmware:['固件与刷写','DFU · USB'],apps:['App 管理','正常模式 · USB'],backup:['备份与校准','正常模式 · USB']};
const compact=matchMedia('(max-width: 790px)');
function menu(open){
  $('toolNav').hidden=!open;
  $('menuToggle').setAttribute('aria-expanded',String(open));
}
menu(!compact.matches);
compact.addEventListener('change',event=>menu(!event.matches));
$('menuToggle').onclick=()=>menu($('toolNav').hidden);
document.addEventListener('keydown',event=>{
  if(event.key==='Escape'&&compact.matches&&!$('toolNav').hidden){
    menu(false);$('menuToggle').focus();
  }
});
document.addEventListener('click',event=>{
  if(compact.matches&&!event.target.closest('#toolNav, #menuToggle'))menu(false);
});
function navigate(event){
  const requested=location.hash.slice(1);
  const page=Object.hasOwn(pages,requested)?requested:'firmware';
  const [title,mode]=pages[page];
  $('backup-panel').hidden=page!=='backup';
  $('deviceActions').hidden=page==='backup';
  $('firmware-panel').hidden=page==='backup';
  $('firmware-view').hidden=page!=='firmware';
  $('apps-view').hidden=page!=='apps';
  $('toolbarTitle').textContent=$('pageTitle').textContent=title;
  $('pageMode').textContent=mode;
  document.querySelectorAll('[data-panel]').forEach(link=>{
    if(link.dataset.panel===page)link.setAttribute('aria-current','page');
    else link.removeAttribute('aria-current');
  });
  if(compact.matches)menu(false);
  if(event){window.scrollTo(0,0);$('pageTitle').focus({preventScroll:true});}
}
addEventListener('hashchange',navigate);
navigate();
const haveSerial=!!navigator.serial;
$('serialHelp').hidden=haveSerial;
$('readBackup').disabled=!haveSerial;
function showInspection(inspect){
  $('readTab').setAttribute('aria-pressed',String(!inspect));
  $('inspectTab').setAttribute('aria-pressed',String(inspect));
  $('backup-read').hidden=inspect;
  $('backup-inspect').hidden=!inspect;
}
$('readTab').onclick=()=>showInspection(false);
$('inspectTab').onclick=()=>showInspection(true);
$('factoryBackupLink').onclick=()=>{
  showInspection(false);
  document.querySelector('[name=method][value=channels]').checked=true;
};
async function preview(){
  const ticket=++screenRequest,canvas=$('lcd'),ctx=canvas.getContext('2d');
  try{
    const r=await fetch(new URL('./screens/'+$('screen').value+'.lcd',import.meta.url));if(!r.ok)throw Error();
    const b=new Uint8Array(await r.arrayBuffer());
    if(ticket!==screenRequest)return;
    if(b.length!==1024)throw Error();
    ctx.clearRect(0,0,128,64);ctx.fillStyle='#34462a';
    for(let y=0;y<64;y++)for(let x=0;x<128;x++)if(b[(y>>3)*128+x]&(1<<(y&7)))ctx.fillRect(x,y,1,1);
  }catch{if(ticket===screenRequest){ctx.clearRect(0,0,128,64);ctx.fillText('暂无预览',6,32);}}
}
$('screen').onchange=preview;preview();
document.addEventListener('studio-activity',e=>{
  $('connection').textContent=e.detail||'串口空闲';
  $('connection').classList.toggle('active',!!e.detail);
  $('readBackup').disabled=!haveSerial||occupied();
  for(const input of document.querySelectorAll('[name=method]'))input.disabled=occupied();
});
function download(name,data){
  const url=URL.createObjectURL(new Blob([data],{type:'application/octet-stream'}));
  const a=document.createElement('a');a.href=url;a.download=name;a.click();
  setTimeout(()=>URL.revokeObjectURL(url),60000);
}
function basename(){return 'TonTo-K10-'+result.manifest.created.replace(/[:.]/g,'-');}
$('saveBin').onclick=()=>{if(result?.manifest.verified)download(basename()+'-calibration-020000.bin',result.files['calibration.bin']);};
$('saveZip').onclick=()=>{
  if(!result)return;
  try{download(basename()+'-'+(result.manifest.verified?'backup':'review')+'.zip',fflate.zipSync(result.files,{level:3}));}
  catch(e){$('readStatus').textContent='打包失败 · '+e.message;}
};
$('stopBackup').onclick=()=>{run?.abort();$('stopBackup').disabled=true;$('readStatus').textContent='正在结束当前读取…';};
function details(rows){
  $('details').replaceChildren();
  for(const [key,value] of rows){
    const term=document.createElement('dt'),desc=document.createElement('dd');
    term.textContent=key;desc.textContent=value;$('details').append(term,desc);
  }
}
$('readBackup').onclick=async()=>{
  if(!haveSerial||occupied())return;
  const mode=document.querySelector('[name=method]:checked').value;
  run=new AbortController();result=null;$('readResult').hidden=true;
  setActivity('选择备份端口');$('readStatus').textContent='请选择正常开机的 K10 Pro USB 端口。';
  const bar=$('readProgress');bar.value=0;
  try{
    const port=await choose([1,65535]);
    setActivity('读取设备');$('readStatus').textContent='核对正常模式握手…';
    $('stopBackup').hidden=false;$('stopBackup').disabled=false;bar.hidden=false;
    result=await readBackup(port,mode,p=>{
      $('readStatus').textContent=p.version+' · '+p.label+' · '+p.sector+' / '+p.sectors+' · '+p.address;
      bar.value=p.done/p.total;
    },run.signal);
    const m=result.manifest;bar.value=1;
    $('readStatus').textContent='读取结束，串口已释放。';
    $('verdict').textContent=m.verified?'读取一致，可以保存备份':'需要复核，请保存诊断 ZIP';
    const rows=[['设备固件',m.firmware],['比对结果',m.compared_sectors+' 个扇区中 '+m.differing_sectors.length+' 个存在差异'],
      ['校准复读',m.independent_calibration_matches?'逐字节一致':'校准数据不一致'],['电池校准 ADC',m.battery_adc.join(' · ')],
      ['校准 SHA-256',m.sha256['calibration.bin']]];
    if(m.uniform_calibration)rows.push(['校准异常','整个扇区为全 00 或全 FF，请重新检查设备。']);
    details(rows);$('readResult').hidden=false;$('saveBin').hidden=!m.verified;
  }catch(e){$('readStatus').textContent=e.name==='NotFoundError'?'已取消选择端口。':e.name==='AbortError'?'读取已停止，本次未生成完整备份。':'读取失败 · '+e.message;}
  finally{if(!result)bar.hidden=true;run=null;$('stopBackup').hidden=true;setActivity(null);}
};
$('inspect').onchange=async()=>{
  const files=[...$('inspect').files],ticket=++inspection,box=$('inspectResult');box.textContent='';
  if(!files.length)return;
  try{
    if(files.length>2||files.some(f=>![SECTOR,LIMIT].includes(f.size)))throw Error('请选择一至两个文件，每个应为 4096 或 2093056 字节。');
    const items=[],lines=[];
    for(const f of files){
      const data=new Uint8Array(await f.arrayBuffer());
      const block=data.length===SECTOR?data:data.subarray(CAL,CAL+SECTOR);
      const info=calibrationInfo(block);
      items.push(block);lines.push(f.name, '校准 SHA-256 '+await sha(block),'电池校准 ADC：'+info.battery.join(' · '));
      if(info.uniform)lines.push('注意：校准扇区为全 00 或全 FF。');
    }
    if(items.length===2){
      const {changed,first}=compare(...items);
      lines.push(changed?'校准区有 '+changed+' 个字节不同，首处物理地址 0x'+(CAL+first).toString(16).toUpperCase():'两个文件的校准扇区逐字节一致。');
    }
    if(ticket===inspection)box.textContent=lines.join('\n');
  }catch(e){if(ticket===inspection)box.textContent=e.message;}
};

let appPort;
const scanApps = $('scanDeviceApps');
const appStatus = $('appDeviceStatus');
const deviceApps = $('deviceApps');
function updateAppControls() {
  scanApps.disabled = !haveSerial || occupied();
  for (const button of deviceApps.querySelectorAll('button')) button.disabled = scanApps.disabled;
}
document.addEventListener('studio-activity', updateAppControls);
updateAppControls();
function showDeviceApps(apps) {
  deviceApps.replaceChildren();
  for (const app of apps) {
    const row = document.createElement('div');
    row.className = 'file-row';
    const label = document.createElement('span');
    label.textContent = (app.slot+1)+' · '+app.name+' '+app.version;
    const button = document.createElement('button');
    button.textContent = '删除';
    button.setAttribute('aria-label','删除 '+app.name);
    button.onclick = async () => {
      if (occupied() || !confirm('从手台删除 '+app.name+' 及其槽内设置？')) return;
      setActivity('删除 App');
      try {
        await removeApp(appPort,app);
        row.remove();
        appStatus.textContent = app.name+' 已删除，8 KiB 槽位已读回校验。';
      } catch (error) {
        deviceApps.replaceChildren();
        appStatus.textContent = '删除未确认，请重新读取设备。'+error.message;
      } finally { setActivity(null); }
    };
    row.append(label,button);deviceApps.append(row);
  }
}
scanApps.onclick = async () => {
  if (occupied()) return;
  setActivity('读取设备应用');
  deviceApps.replaceChildren();
  try {
    appPort = await choose(65535);
    const apps = await installedApps(appPort);
    showDeviceApps(apps);
    appStatus.textContent = '已读取 '+apps.length+' 个可删除的 App。';
  } catch (error) {
    appStatus.textContent = error.name === 'NotFoundError' ? '已取消选择端口。' : error.message;
  } finally { setActivity(null); }
};
