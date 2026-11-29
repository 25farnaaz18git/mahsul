import {lazy,Suspense,useState} from 'react'
import {useLang} from '../locales'
import {useResource} from '../services/client'
import type {Observation,Farm} from '../services/models'
const Drawing=lazy(()=>import('./FarmIllustration'))
const keys:Record<string,string>={ph:'ph',ec:'ec',water_temp:'waterTemp',air_temp:'airTemp',humidity:'rh',dissolved_oxygen:'do',ppfd:'light'}
export default function FarmSection({farm}:{farm:Farm}){const {t}=useLang(),[view,setView]=useState<'section'|'overview'>('section'),q=useResource<Observation[]>('/observations?farm_id='+farm.id),values:Record<string,number>={}
for(const r of q.data||[]){const k=keys[r.parameter];if(k&&r.data_mode==='live'&&r.quality_state!=='stale'&&r.value_num!==null&&!(k in values))values[k]=r.value_num}
return <section className="glass field-card"><h2>{t('System cross-section')}</h2><p>{t('Conceptual infrastructure. Instruments show the latest available farm readings.')}</p><div className="segmented">{(['section','overview'] as const).map(k=><button key={k} aria-pressed={view===k} onClick={()=>setView(k)}>{t(k==='section'?'Root chamber':'Isometric view')}</button>)}</div><Suspense><Drawing compact system={farm.system_type==='aeroponics'?'aero':'hydro'} deepWater={farm.system_subtype==='dwc'} view={view} zones={1} zone={0} values={values} educational={false}/></Suspense></section>}
