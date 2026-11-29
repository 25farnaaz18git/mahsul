import { useId, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { ArrowLeftRight, CloudSun, Droplets, Leaf, MapPin, Mountain, ThermometerSun, Wind } from 'lucide-react'
import { useLang, type Lang } from '../locales'
import { useResource, request, query } from '../services/client'
import { useSession } from '../services/session'
import { useFieldContext } from './FieldContext'
import { Notice, QueryState } from './FieldUI'
import { regionalCopy as copy } from './regional-language'
import borders from './regional-map.json'
import './regional-intelligence.css'

interface City {id:string;city:string;city_ar?:string;latitude:number;longitude:number;elevation_m:number|null}
interface Region {id:string;name:string;name_ar?:string;cities:City[]}
interface Station extends City {region:Region}
interface Summary {count:number;mean:number|null;min?:number|null;max:number|null;unit:string}
interface Climate {metrics?:Record<string,Summary>;extreme_heat_days_gte_40c?:number}
interface WaterSample {location_id:string;source_type:string;parameter:string;value:number|null;min_value:number|null;max_value:number|null;unit:string;basis:string|null;sample_count:number|null;sample_date:string|null}
interface Profile {status:string;period?:{from:string;to:string};climate?:Climate}
interface Observation {at:string;metric:string;value:number|null;unit:string}
interface Comparison {location_id:string;climate:Climate;air_quality?:{metrics?:Record<string,Summary>}}
interface Bucket {key:string;value:number|null;count:number}
type Tab='climate'|'water'|'air'|'compare'
const climateKeys=['temperature_2m_max','temperature_2m_min','relative_humidity_2m_mean','vapour_pressure_deficit_max','et0_fao_evapotranspiration']
const airKeys=['pm25','pm10','dust','ozone','no2','so2']
const number=(v:number|null|undefined,lang:Lang,digits=1)=>v==null||!Number.isFinite(v)?'—':new Intl.NumberFormat(lang,{maximumFractionDigits:digits}).format(v)
const cityName=(s:City,lang:Lang)=>lang==='ar'&&s.city_ar?s.city_ar:copy(s.city.toLowerCase(),lang,s.city)
const project=(lon:number,lat:number)=>[(lon-32.5)*23,(33.8-lat)*23.4]
const dayLabel=(key:string,lang:Lang,monthly=false)=>new Intl.DateTimeFormat(lang,{month:monthly?'short':'numeric',day:monthly?undefined:'numeric',timeZone:'UTC'}).format(new Date(key+(key.length===7?'-01':'')+'T00:00:00Z'))
const yearRange=(p:Profile|undefined)=>{const a=Number(p?.period?.from.slice(0,4)),b=Number(p?.period?.to.slice(0,4));return a>0&&b>=a&&b-a<100?Array.from({length:b-a+1},(_,i)=>b-i):[]}
function useReport<T>(path:string,payload:Record<string,unknown>|null){
  const {user}=useSession(),{lang}=useLang()
  return useQuery({queryKey:['regional-report',user?.uid,lang,path,payload],enabled:!!user&&!!payload,retry:false,
    queryFn:({signal})=>request<T>(path,{method:'POST',data:payload,signal})})
}

function StationMap({stations,station,choose,lang}:{stations:Station[];station:Station;choose:(id:string)=>void;lang:Lang}){
  const id='sa'+useId().replace(/[^\w-]/g,'')
  return <figure className="geo-map">
    <figcaption><MapPin size={16}/>{copy('atlas',lang)}</figcaption>
    <svg viewBox="0 0 580 420" role="group" aria-label={copy('place',lang)}>
      <defs>
        <linearGradient id={id+'sea'} x2="1" y2="1"><stop stopColor="#123b40"/><stop offset="1" stopColor="#327270"/></linearGradient>
        <linearGradient id={id+'land'} x1=".2" y1=".9" x2=".8" y2="0"><stop stopColor="#5a7961"/><stop offset=".48" stopColor="#739a74"/><stop offset="1" stopColor="#b9b886"/></linearGradient>
        <pattern id={id+'hatch'} width="5" height="5" patternUnits="userSpaceOnUse"><path d="m-1 1 2-2m-1 6 5-5m-1 6 2-2" stroke="#d7e3b3" strokeWidth=".5" opacity=".33"/></pattern>
      </defs>
      <rect width="580" height="420" fill={'url(#'+id+'sea)'}/>
      <g stroke="#79a28c" fill="#426958" strokeWidth=".8" strokeLinejoin="round">{Object.entries(borders).filter(([k])=>k!=='SAU').map(([code,d])=><path key={code} d={d}/>)}</g>
      <path d={borders.SAU} fill={'url(#'+id+'land)'} stroke="#d9e6b3" strokeWidth="1.6"/>
      <path d={borders.SAU} fill={'url(#'+id+'hatch)'}/>
      <g stroke="#eaf3cb" strokeWidth=".6" opacity=".23">{[35,40,45,50,55].map(v=><path key={v} d={`M${project(v,0)[0]} 0v420`}/>)}{[20,25,30].map(v=><path key={v} d={`M0 ${project(0,v)[1]}h580`}/>)}</g>
      {stations.filter(s=>Number.isFinite(s.latitude)&&Number.isFinite(s.longitude)).map(s=>{
        const [x,y]=project(s.longitude,s.latitude),active=s.id===station.id,name=cityName(s,lang)
        return <g key={s.id} transform={`translate(${x} ${y})`} className={'geo-dot'+(active?' is-active':'')} role="button" tabIndex={0} aria-label={name} aria-pressed={active}
          onClick={()=>choose(s.id)} onKeyDown={e=>{if(e.key===' '||e.key==='Enter'){e.preventDefault();choose(s.id)}}}>
          <circle r="16" fill="transparent"/>{active&&<circle className="geo-radar" r="13" fill="none" stroke="#f1fac7" strokeWidth="1.2"/>}
          <circle className="geo-station" r={active?5.7:4.4} fill={active?'#effbc3':'#c8e3bc'} stroke="#224535" strokeWidth="2"/>
          <text x="10" y="3.5" direction={lang==='ar'?'rtl':'ltr'} textAnchor={lang==='ar'?'end':'start'}>{name}</text>
        </g>
      })}
      <g className="geo-compass" transform="translate(548 45)"><path d="M0-12 5 5 0 2-5 5Z" fill="#e3eebe"/><path d="M0-12v14l5 3Z" fill="#8eaa92"/><text y="20" textAnchor="middle">N</text></g>
    </svg>
    <small dir="ltr">Natural Earth · 1:110m</small>
  </figure>
}

function Insight({text,lang}:{text:string;lang:Lang}){
  return <aside className="geo-insight"><Leaf size={18}/><div><strong>{copy('guidance',lang)}</strong><p>{copy(text,lang)}</p></div></aside>
}
function Stat({label,value,unit,lang}:{label:string;value:number|null|undefined;unit?:string;lang:Lang}){
  return <div className="geo-stat"><small>{copy(label,lang)}</small><strong><bdi>{number(value,lang)}</bdi> <em dir="ltr">{unit}</em></strong></div>
}
function buckets(rows:Observation[],metric:string,monthly:boolean,year?:number):Bucket[]{
  const values=new Map<string,{total:number;count:number}>()
  for(const row of rows){
    if(row.metric!==metric||row.value==null||!Number.isFinite(row.value)||!/^\d{4}-\d{2}-\d{2}/.test(row.at))continue
    const key=row.at.slice(0,monthly?7:10), b=values.get(key)??{total:0,count:0}
    b.total+=row.value;b.count++;values.set(key,b)
  }
  const keys=monthly&&year?Array.from({length:12},(_,m)=>year+'-'+String(m+1).padStart(2,'0')):[...values.keys()].sort()
  return keys.map(key=>{const v=values.get(key);return {key,value:v?v.total/v.count:null,count:v?.count??0}})
}
function Plot({rows,metric,lang,monthly=false,year,empty}:{rows:Observation[];metric:string;lang:Lang;monthly?:boolean;year?:number;empty:string}){
  const id='gr'+useId().replace(/[^\w-]/g,''), series=useMemo(()=>buckets(rows,metric,monthly,year),[rows,metric,monthly,year])
  const recorded=series.filter(s=>s.count>0),unit=rows.find(s=>s.metric===metric&&s.unit)?.unit??''
  if(!recorded.length)return <p className="geo-empty">{copy(empty,lang)}</p>
  return <div className="geo-plot">
    <div className="geo-plot-title"><strong>{copy(metric,lang)}</strong><span dir="ltr">{unit}</span></div>
    <div dir="ltr" className="geo-chart" aria-label={copy(metric,lang)}>
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={series} margin={{top:10,right:12,bottom:4,left:0}}>
          <defs><linearGradient id={id} x1="0" y1="0" x2="0" y2="1"><stop stopColor="#398e75" stopOpacity=".38"/><stop offset="1" stopColor="#398e75" stopOpacity=".015"/></linearGradient></defs>
          <CartesianGrid vertical={false} stroke="#426a5436" strokeDasharray="3 5"/>
          <XAxis dataKey="key" tickFormatter={d=>dayLabel(d,lang,monthly)} minTickGap={18} tick={{fontSize:11,fill:'#466251'}} axisLine={false} tickLine={false}/>
          <YAxis width={45} tickFormatter={v=>number(v,lang)} domain={['auto','auto']} tick={{fontSize:11,fill:'#466251'}} axisLine={false} tickLine={false}/>
          <Tooltip labelFormatter={d=>dayLabel(String(d),lang,monthly)} formatter={v=>[number(Number(v),lang,2)+' '+unit,copy(metric,lang)]} contentStyle={{borderRadius:8,background:'#f8fbf2',border:'1px solid #c1d1bf',fontSize:12}}/>
          <Area type="linear" dataKey="value" connectNulls={false} stroke="#216c56" strokeWidth={2.5} dot={recorded.length<14?{r:2.8,fill:'#f1f5dd',strokeWidth:1.5}:false} fill={'url(#'+id+')'} isAnimationActive={false}/>
        </AreaChart>
      </ResponsiveContainer>
    </div>
    <div className="geo-coverage"><span>{copy('last',lang)} <bdi>{recorded[0].key} – {recorded[recorded.length-1].key}</bdi></span><span>{number(recorded.reduce((a,r)=>a+r.count,0),lang)} {copy('samples',lang)}</span></div>
    <details className="geo-values"><summary>{copy('series',lang)}</summary><table><thead><tr><th>{copy('date',lang)}</th><th>{copy('mean',lang)} <bdi>{unit}</bdi></th><th>{copy('samples',lang)}</th></tr></thead>
      <tbody>{series.map(r=><tr key={r.key}><th><bdi>{r.key}</bdi></th><td>{number(r.value,lang,2)}</td><td>{number(r.count,lang)}</td></tr>)}</tbody></table></details>
  </div>
}

function ClimatePanel({station,profile,lang}:{station:Station;profile:Profile|undefined;lang:Lang}){
  const years=yearRange(profile),[chosen,setYear]=useState(0),[metric,setMetric]=useState(climateKeys[0])
  const year=years.includes(chosen)?chosen:years[0]
  const q=useResource<{observations:Observation[];source?:string}>(year?'/regions/'+station.region.id+'/climate?'+query({location_id:station.id,metric,from:year+'-01-01',to:year+'-12-31'}):null)
  return <><div className="geo-heading"><div><h3>{copy('chart',lang)}</h3><p>{copy('monthly',lang)}</p></div>
    <div className="geo-filters"><label>{copy('year',lang)}<select value={year??''} onChange={e=>setYear(Number(e.target.value))}>{years.map(y=><option key={y} value={y}>{number(y,lang,0).replace(/[,٬]/g,'')}</option>)}</select></label><label>{copy('metric',lang)}<select value={metric} onChange={e=>setMetric(e.target.value)}>{climateKeys.map(k=><option value={k} key={k}>{copy(k,lang)}</option>)}</select></label></div></div>
    <QueryState q={q}/>{q.data&&<><Plot rows={q.data.observations} metric={metric} lang={lang} monthly year={year} empty="noClimate"/><p className="geo-source">{copy('source',lang)} · <bdi>{q.data.source}</bdi></p></>}
    {!years.length&&profile&&<p className="geo-empty">{copy('noClimate',lang)}</p>}<Insight text="outdoor" lang={lang}/></>
}
function WaterPanel({station,lang}:{station:Station;lang:Lang}){
  const q=useResource<{parameters:WaterSample[]}>('/regions/'+station.region.id+'/water-quality')
  const samples=q.data?.parameters.filter(s=>s.location_id===station.id)
  return <><h3>{copy('chemistry',lang)}</h3><QueryState q={q}/>
    {samples?.length?<div className="geo-waters">{samples.map((s,i)=><article key={s.parameter+s.source_type+i}><Droplets size={20}/><small>{copy(s.source_type,lang)}</small><h4>{copy(s.parameter,lang)}</h4>
      <strong>{number(s.value,lang,2)} <em dir="ltr">{s.unit}</em></strong><p>{copy('low',lang)} {number(s.min_value,lang,2)} · {copy('high',lang)} {number(s.max_value,lang,2)}</p>
      {s.sample_count!=null&&<p>{copy('samples',lang)} · {number(s.sample_count,lang)}</p>}
      {s.sample_date&&<p><bdi>{s.sample_date}</bdi></p>}{s.basis&&<footer>{copy('source',lang)} · <bdi>{s.basis}</bdi></footer>}</article>)}</div>:samples&&<p className="geo-empty">{copy('noWater',lang)}</p>}
    <Insight text="waterTip" lang={lang}/></>
}
function AirPanel({station,lang}:{station:Station;lang:Lang}){
  const [metric,setMetric]=useState('pm25'),q=useResource<{air_quality:Observation[]}>('/regions/'+station.region.id+'/air-quality')
  return <><div className="geo-heading"><div><h3>{copy('airChart',lang)}</h3><p>{copy('daily',lang)} · <bdi>{lang==='ar'?station.region.name_ar??station.region.name:station.region.name}</bdi></p></div><label>{copy('metric',lang)}<select value={metric} onChange={e=>setMetric(e.target.value)}>{airKeys.map(k=><option key={k} value={k}>{copy(k,lang)}</option>)}</select></label></div>
    <QueryState q={q}/>{q.data&&<Plot rows={q.data.air_quality} metric={metric} lang={lang} empty="noAir"/>}<Insight text="particles" lang={lang}/></>
}
function Compare({station,stations,lang}:{station:Station;stations:Station[];lang:Lang}){
  const [choice,choose]=useState(''),others=stations.filter(s=>s.id!==station.id),other=others.find(s=>s.id===choice)??others[0]
  const q=useReport<{locations:Comparison[]}>('/regions/compare',other?{location_ids:[station.id,other.id]}:null)
  const measures=[['temperature_2m_max','heat'],['relative_humidity_2m_mean','humidity'],['vapour_pressure_deficit_max','vapour_pressure_deficit_max'],['dust','dust']]
  return <><div className="geo-heading"><div><h3>{copy('compare',lang)}</h3><p>{copy('rule',lang)}</p></div>
    {other&&<label>{copy('other',lang)}<select value={other.id} onChange={e=>choose(e.target.value)}>{others.map(s=><option key={s.id} value={s.id}>{cityName(s,lang)}</option>)}</select></label>}</div>
    {!other?<p className="geo-empty">{copy('noOther',lang)}</p>:<><QueryState q={q}/>{q.data&&<div className="geo-table-wrap"><table className="geo-compare"><thead><tr><th>{copy('metric',lang)}</th><th>{cityName(station,lang)}</th><th>{cityName(other,lang)}</th></tr></thead>
      <tbody>{measures.map(([key,label])=><tr key={key}><th>{copy(label,lang)}</th>{[station,other].map(s=>{
        const row=q.data.locations.find(item=>item.location_id===s.id),m=(key==='dust'?row?.air_quality?.metrics:row?.climate.metrics)?.[key]
        return <td key={s.id}>{m&&m.mean!==null?<><bdi>{number(m.mean,lang,2)}</bdi> <small dir="ltr">{m.unit}</small></>:copy('noData',lang)}</td>
      })}</tr>)}</tbody></table></div>}</>}</>
}
function Advanced({station,profile,lang,system}:{station:Station;profile:Profile|undefined;lang:Lang;system:string}){
  const [open,setOpen]=useState(false),[tool,setTool]=useState<'match'|'replay'>('match'),[chosen,setYear]=useState(0),[month,setMonth]=useState(7)
  const years=yearRange(profile),year=years.includes(chosen)?chosen:years[0]
  const match=useReport<{candidates:{crop:string;suitability_score:number;constraints:string[]}[]}>('/crops/match',open&&tool==='match'?{location_id:station.id,system_type:system}:null)
  const replay=useReport<{series:Observation[]}>('/climate/simulate',open&&tool==='replay'&&year?{location_id:station.id,year,month}:null)
  return <details className="glass geo-more" onToggle={e=>setOpen(e.currentTarget.open)}><summary>{copy('use',lang)}</summary>
    <div className="geo-more-body"><div className="geo-tabs">{(['match','replay'] as const).map(v=><button type="button" key={v} aria-pressed={v===tool} onClick={()=>setTool(v)}>{copy(v,lang)}</button>)}</div>
    {tool==='match'?<><p>{copy('rankNote',lang)}</p><QueryState q={match}/>{match.data?.candidates?.length?<ul className="geo-ranks">{match.data.candidates.map((c,i)=><li key={c.crop}><span>{number(i+1,lang)}</span><div><strong>{copy(c.crop.toLowerCase(),lang,c.crop)}</strong>{c.constraints.length>0&&<small>{copy('cooling',lang)}</small>}</div><div><bdi>{number(c.suitability_score,lang)}/100</bdi><small>{copy('score',lang)}</small></div></li>)}</ul>:match.data&&<p>{copy('noMatch',lang)}</p>}</>:
      <><div className="geo-heading"><p>{copy('replayNote',lang)}</p><div className="geo-filters"><label>{copy('year',lang)}<select value={year??''} onChange={e=>setYear(+e.target.value)}>{years.map(y=><option key={y} value={y}>{y}</option>)}</select></label><label>{copy('month',lang)}<select value={month} onChange={e=>setMonth(+e.target.value)}>{Array.from({length:12},(_,i)=><option key={i} value={i+1}>{new Intl.DateTimeFormat(lang,{month:'long',timeZone:'UTC'}).format(new Date(Date.UTC(2020,i,1)))}</option>)}</select></label></div></div><QueryState q={replay}/>{replay.data&&<Plot rows={replay.data.series} metric="temperature_2m_max" lang={lang} empty="noClimate"/>}</>}
    </div></details>
}

export default function RegionalIntelligence({gov=false}:{gov?:boolean}={}){
  const {lang}=useLang(),{farm}=useFieldContext(),q=useResource<Region[]>('/regions')
  const [chosen,choose]=useState(''),[tab,setTab]=useState<Tab>('climate'),stations=useMemo(()=>q.data?.flatMap(region=>region.cities.map(c=>({...c,region})))??[],[q.data])
  const station=stations.find(s=>s.id===chosen)??stations.find(s=>s.city.toLowerCase()===farm?.city?.toLowerCase())??stations.find(s=>s.region.name.toLowerCase()===farm?.region?.toLowerCase())??stations[0]
  const profile=useResource<Profile>(station?'/regions/'+station.region.id+'/profile?'+query({location_id:station.id}):null)
  const p=profile.data,climate=p?.climate,maximum=climate?.metrics?.temperature_2m_max,humidity=climate?.metrics?.relative_humidity_2m_mean
  const tabs=[['climate',CloudSun],['water',Droplets],['air',Wind],['compare',ArrowLeftRight]] as const
  return <div className="geo-intelligence" dir={lang==='ar'?'rtl':'ltr'}><QueryState q={q}/>
    {!station&&q.data&&<Notice>{copy('noStations',lang)}</Notice>}
    {station&&<><section className="glass geo-overview">
      <StationMap stations={stations} station={station} choose={choose} lang={lang}/>
      <div className="geo-station-profile"><label>{copy('place',lang)}<select value={station.id} onChange={e=>choose(e.target.value)}>{stations.map(s=><option key={s.id} value={s.id}>{cityName(s,lang)}</option>)}</select></label>
        <h2>{cityName(station,lang)}</h2><div className="geo-loc"><span><MapPin size={14}/><bdi>{number(station.latitude,lang,2)}° N · {number(station.longitude,lang,2)}° E</bdi></span>{station.elevation_m!=null&&<span title={copy('elevation',lang)}><Mountain size={14}/><bdi>{number(station.elevation_m,lang)} m</bdi></span>}</div>
        <QueryState q={profile}/>{p?.status==='ok'?<><p className="geo-period">{copy('period',lang)} · <bdi>{p.period?.from.slice(0,4)}–{p.period?.to.slice(0,4)}</bdi></p>
          <div className="geo-stats"><Stat label="heat" value={maximum?.mean} unit={maximum?.unit} lang={lang}/><Stat label="humidity" value={humidity?.mean} unit={humidity?.unit} lang={lang}/></div>
          {climate?.extreme_heat_days_gte_40c!=null&&<div className="geo-heat"><ThermometerSun size={18}/><div><strong>{number(climate.extreme_heat_days_gte_40c,lang)} · {copy('hotDays',lang)}</strong><small>{copy('allYears',lang)}</small></div></div>}</>:p&&<p>{copy('noProfile',lang)}</p>}
        <p className="geo-ref-badge" style={{marginTop:'10px',fontSize:'12px',opacity:0.85}}>{lang==='ar'?'بيانات مرجعية إقليمية (ليست قراءات مستشعرات الدفيئة الحية)':lang==='hi'?'क्षेत्रीय संदर्भ डेटा (लाइव ग्रीनहाउस सेंसर रीडिंग नहीं)':'Regional reference archive (not live greenhouse sensor readings)'}</p>
        {farm&&<Link className="quiet-button" style={{marginTop:'10px',display:'inline-flex'}} to="/copilot" state={{farmId:farm.id,prompt:`How do ${station.city} climate and water quality affect my ${farm.system_type} farm?`}}>{lang==='ar'?'اسأل المساعد الزراعي ↗':lang==='hi'?'एग्रीकोपायलट से पूछें ↗':'Ask AgriCopilot ↗'}</Link>}
      </div></section>
      <section className="glass geo-panel"><nav className="geo-tabs" aria-label={copy('archive',lang)}>{tabs.map(([key,Icon])=><button type="button" key={key} aria-pressed={key===tab} onClick={()=>setTab(key)}><Icon size={16}/>{copy(key,lang)}</button>)}</nav>
        <div className="geo-tab-content" key={station.id+tab}>{tab==='climate'?<ClimatePanel station={station} profile={p} lang={lang}/>:tab==='water'?<WaterPanel station={station} lang={lang}/>:tab==='air'?<AirPanel station={station} lang={lang}/>:<Compare station={station} stations={stations} lang={lang}/>}</div>
      </section><Advanced key={station.id} station={station} profile={p} lang={lang} system={farm?.system_type??'hydroponics'}/>
    </>}
    {gov&&<Notice>{copy('gov',lang)}</Notice>}
  </div>
}
