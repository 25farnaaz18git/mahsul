import {useEffect,useRef} from 'react'
import {useReducedMotion} from 'framer-motion'

// Two reusable texture planes move independently of the scroll-controlled camera.
export function JournalAtmosphere(){const ref=useRef<HTMLDivElement>(null),reduced=useReducedMotion()
useEffect(()=>{const el=ref.current,stage=el?.parentElement;if(!stage||!el||reduced)return;let frame=0
const point=(e:PointerEvent)=>{if(e.pointerType!=='mouse')return;const bounds=stage.getBoundingClientRect(),x=(e.clientX-bounds.left)/bounds.width-.5,y=(e.clientY-bounds.top)/bounds.height-.5;cancelAnimationFrame(frame);frame=requestAnimationFrame(()=>{stage.style.setProperty('--look-x',x*22+'px');stage.style.setProperty('--look-y',y*12+'px')})}
const observer=new IntersectionObserver(([entry])=>el.style.animationPlayState=entry.isIntersecting?'running':'paused');observer.observe(stage);stage.addEventListener('pointermove',point);return()=>{observer.disconnect();cancelAnimationFrame(frame);stage.removeEventListener('pointermove',point)}},[reduced])
return <div className="journal-atmosphere" ref={ref} aria-hidden="true"><div className="sun-halo"/><div className="sand-grain"/><div className="sand-grain near"/></div>}
export function SurveyLens({step}:{step:number}){return <svg viewBox="0 0 240 240" className="survey-lens" aria-hidden="true"><circle cx="120" cy="120" r="99" fill="none" stroke="currentColor" strokeWidth=".5"/><circle cx="120" cy="120" r="91" fill="none" stroke="currentColor" strokeDasharray="1 7" strokeWidth="3"/><path d="M120 13v24m0 166v24M13 120h24m166 0h24m-86 0h6m-3-3v6" stroke="currentColor"/><circle cx="120" cy="120" r="99" pathLength="8" fill="none" stroke="#dcf9a4" strokeWidth="2" strokeDasharray={(step+1)+' 8'} transform="rotate(-90 120 120)"/></svg>}
