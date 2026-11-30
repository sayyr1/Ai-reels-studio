/* A shared source-keyframe adapter. Preview and PNG renderer call the same clock. */
(() => {
 'use strict';
 const spec=JSON.parse(document.getElementById('motion-spec').textContent);
 const root=document.getElementById('root'), layer=root.querySelector('.reference-layer');
 const effects=[];
 for(const event of spec.motion_events){
  const source=spec.motion_sources[event.profile];
  const element=root.querySelector('[data-role="'+event.role+'"]');
  if(!source||!element)throw Error('Missing motion profile/role: '+event.profile+'/'+event.role);
  const frames=source.keyframes.map(frame=>({...frame,easing:source.easing}));
  const animation=element.animate(frames,{duration:source.duration*1000,fill:'both',easing:'linear'});
  animation.pause();effects.push({animation,event,source});
 }
 window.renderAt=t=>{
  for(const {animation,event,source} of effects){
   const progress=Math.max(0,Math.min(1,(t-event.at)/event.duration));
   animation.currentTime=(source.from+(source.to-source.from)*progress)*source.duration*1000;
  }
  // Transitions are contextual short exits, never a full native loop followed by blank hold.
  layer.style.opacity=layer.classList.contains('paper')?'1':String(Math.max(0,Math.min(1,t/.16,(spec.duration-t)/.24)));
  const page=root.querySelector('.paper-page');
  if(page){const p=Math.max(0,Math.min(1,(t-spec.focus_at)/1.2));const eased=p*p*(3-2*p);page.style.transform='translateY('+(-18*eased)+'px) scale('+(1+.035*eased)+')';}
 };
 window.addEventListener('editorial-seek',e=>window.renderAt(e.detail.time));
 document.fonts.ready.then(()=>window.renderAt(0));
})();
