let current=null;
export function occupied(){return current!==null;}
export function setActivity(name){
  current=name;
  document.dispatchEvent(new CustomEvent('studio-activity',{detail:name}));
}
