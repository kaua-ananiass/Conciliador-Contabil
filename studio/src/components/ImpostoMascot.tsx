import './imposto-mascot.css';

export type ContiaActivity='idle'|'organizing'|'searching'|'writing';

/** Contia is drawn as vector layers so the face stays crisp at every size. */
export function ContiaMascot({state='idle',small=false,activity='idle'}:{state?:'idle'|'thinking'|'responding'|'success'|'error';small?:boolean;activity?:ContiaActivity}){
 return <span className={`imposto-mascot contia-mascot ${small?'compact':''} is-${state} activity-${activity}`} data-activity={activity} aria-hidden="true">
  <span className="imposto-mascot-glow"/>
  <span className="imposto-mascot-body">
   <svg className="contia-character" viewBox="0 0 200 220" fill="none" focusable="false">
    <circle cx="117" cy="34" r="25" fill="#344f47"/>
    <path d="M120 19c10 1 15 8 15 16" stroke="#527468" strokeWidth="4" strokeLinecap="round"/>
    <path d="M37 95C34 56 68 43 102 45c42-8 66 18 68 51l5 62c-3 34-26 54-70 54-43 0-67-16-72-51l4-66Z" fill="#304c44"/>
    <path d="M43 82c25 2 47-7 63-18 23 2 42 8 56 19 10 20 13 54 8 77-16 16-42 23-66 23-26 0-50-7-69-23-5-26-3-54 8-78Z" fill="#9bd2bb"/>
    <path d="M35 85c4-29 29-40 65-40 33-4 52 7 64 31-14-11-33-16-58-12-20 11-41 20-71 21Z" fill="#304c44"/>
    <path d="m139 68 18-6" stroke="#e4c88b" strokeWidth="4" strokeLinecap="round"/>
    <path d="M35 159c22 13 44 19 69 19 23 0 47-5 66-18-5 35-28 50-65 52-35-1-59-16-70-53Z" fill="#304c44"/>
    <path d="m78 184 27 9 26-9-26 24-27-24Z" fill="#f0f1e2"/>
    <g className="contia-glasses" stroke="#527f6d" strokeWidth="3.4">
     <rect x="51" y="94" width="45" height="39" rx="14"/>
     <rect x="108" y="94" width="45" height="39" rx="14"/>
     <path d="M96 110c4-3 8-3 12 0"/>
    </g>
    <g className="contia-gaze">
     <g className="contia-eye" style={{transformOrigin:'75px 114px'}}><ellipse cx="75" cy="114" rx="6.4" ry="10" fill="#254a3d"/></g>
     <g className="contia-eye" style={{transformOrigin:'131px 114px'}}><ellipse cx="131" cy="114" rx="6.4" ry="10" fill="#254a3d"/></g>
    </g>
    <path className="contia-smile" d="M94 148q9 8 18 0" stroke="#4b7f69" strokeWidth="3.4" strokeLinecap="round"/>
    <path className="contia-happy-smile" d="M92 147q11 15 22 0" stroke="#4b7f69" strokeWidth="3.4" strokeLinecap="round"/>
    <g className="contia-prop contia-organizing" style={{transformOrigin:'165px 183px'}}>
     <g className="contia-sheet-back"><rect x="133" y="145" width="51" height="65" rx="7" transform="rotate(10 158 177)" fill="#678c7b"/></g>
     <g className="contia-sheet-middle"><rect x="130" y="143" width="51" height="65" rx="7" transform="rotate(-7 155 175)" fill="#b6d7c6"/></g>
     <g className="contia-sheet-front"><rect x="135" y="141" width="51" height="65" rx="7" fill="#edf1df"/><path d="M146 157h28m-28 10h28m-28 10h17" stroke="#86a792" strokeWidth="3.2" strokeLinecap="round"/><path d="m151 190 5 5 12-12" stroke="#497d63" strokeWidth="3.2" strokeLinecap="round"/></g>
    </g>
    <g className="contia-prop contia-writing" style={{transformOrigin:'163px 184px'}}>
     <g transform="rotate(6 161 179)"><rect x="132" y="143" width="56" height="67" rx="7" fill="#edf1df"/><path d="M143 157h22" stroke="#b2c8b3" strokeWidth="3" strokeLinecap="round"/><path className="contia-written-line line-one" d="M143 171h29" stroke="#638a70" strokeWidth="2.8" strokeLinecap="round"/><path className="contia-written-line line-two" d="M143 182h23" stroke="#638a70" strokeWidth="2.8" strokeLinecap="round"/></g>
     <g className="contia-pencil-motion" style={{transformOrigin:'165px 175px'}}>
      <g transform="rotate(33 169 160)"><rect x="165" y="139" width="7" height="34" rx="2" fill="#dfbe76"/><path d="m165 173 3.5 9 3.5-9" fill="#e5d6ae"/><path d="m167 178 1.5 4 1.5-4" fill="#355746"/><path d="M168.5 144v24" stroke="#b48d48" strokeWidth="1.3"/></g>
     </g>
    </g>
    <g className="contia-prop contia-searching" style={{transformOrigin:'156px 174px'}}>
     <g className="contia-loupe-motion">
      <path d="m160 158 21 28" stroke="#304c44" strokeWidth="10" strokeLinecap="round"/>
      <circle cx="145" cy="138" r="25" fill="#bce8d7" fillOpacity=".55" stroke="#3f6a58" strokeWidth="6"/>
      <circle cx="145" cy="138" r="20" stroke="#91c5ae" strokeWidth="1.5"/>
      <path d="M131 135c1-7 6-12 13-12" stroke="#edf9ec" strokeOpacity=".85" strokeWidth="3" strokeLinecap="round"/>
     </g>
    </g>
   </svg>
  </span>
 </span>;
}
