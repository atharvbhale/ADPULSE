import { useEffect, useMemo, useRef, useState } from 'react'
import { Activity, ArrowUpRight, BadgeCheck, BrainCircuit, CheckCircle2, ChevronDown, ChevronRight, Circle, CircleHelp, Command, Download, Eye, FileImage, FileText, FlaskConical, Gauge, Layers3, Lightbulb, LoaderCircle, Menu, Plus, Radar, RefreshCw, Search, ShieldCheck, Sparkles, Upload, X } from 'lucide-react'
import { api } from '../lib/api'
import type { Ad, Analysis, AnalysisJob, FrameObservation, MetaAdImportResult, UserIdentity, Workspace } from '../lib/api'
import AuthScreen from '../components/AuthScreen'
import MetaImportDialog from '../components/MetaImportDialog'
import ConversionPanel from '../components/ConversionPanel'
import AdCopyDialog from '../components/AdCopyDialog'
import type { AdCopyValues } from '../components/AdCopyDialog'
import IntelligenceModules from '../components/IntelligenceModules'
import { DEMO_ADS, DEMO_ANALYSES, DEMO_RECORDS, DEMO_WORKSPACE } from '../lib/demoData'
import WorkspaceDialog from '../components/WorkspaceDialog'

const nav = [{name:'Overview',icon:Gauge},{name:'Creative Library',icon:Search},{name:'Creative X-Ray',icon:Activity},{name:'Creative Compare',icon:Layers3},{name:'Creative Genome',icon:Layers3},{name:'White-Space Radar',icon:Radar},{name:'Experiment Forge',icon:FlaskConical},{name:'Creative Challenge',icon:BrainCircuit}]
const titleCase=(s:string)=>s.replaceAll('_',' ').replace(/\b\w/g,c=>c.toUpperCase())

const scanStages = [
  { id: 'preparing', label: 'Prepare source', detail: 'Check captured copy and selected media.' },
  { id: 'media_validation', label: 'Validate media', detail: 'Inspect the original creative and video metadata.' },
  { id: 'provider_processing', label: 'Gemini analysis', detail: 'Analyse messaging, visual execution and audio.' },
  { id: 'evidence_validation', label: 'Validate evidence', detail: 'Check provenance, timestamps and score coverage.' },
  { id: 'saving_result', label: 'Save diagnosis', detail: 'Persist the analysis and source-linked evidence.' },
]

function ScanProgress({ job, elapsed }: { job: AnalysisJob | null; elapsed: number }) {
  const activeIndex = scanStages.findIndex(stage => stage.id === job?.stage)
  const minutes = Math.floor(elapsed / 60)
  const seconds = elapsed % 60
  return <section className="scan-progress" aria-live="polite" aria-label="Creative analysis progress">
    <div className="scan-progress-head">
      <div><span className="eyebrow">ANALYSIS IN PROGRESS</span><h4>{job?.status === 'queued' ? 'Queued for analysis' : 'Analysing your creative'}</h4></div>
      <span className="scan-elapsed">{minutes}:{String(seconds).padStart(2, '0')} elapsed</span>
    </div>
    <div className="scan-indeterminate" role="progressbar" aria-label="Analysis is running; completion percentage unavailable"><i /></div>
    <div className="scan-stage-list">
      {scanStages.map((stage, index) => {
        const complete = job?.stage === 'completed' || (activeIndex >= 0 && index < activeIndex)
        const active = job?.stage === stage.id
        return <div className={`scan-stage ${complete ? 'complete' : active ? 'active' : ''}`} key={stage.id}>
          {complete ? <CheckCircle2 size={15} /> : active ? <LoaderCircle className="spin" size={15} /> : <Circle size={13} />}
          <span>{stage.label}</span>
        </div>
      })}
    </div>
    <p className="scan-stage-message">{job?.message || 'Starting the analysis worker…'}</p>
    <small>Progress reflects backend processing stages, not a fabricated completion percentage.</small>
  </section>
}

type EvidenceMixItem = { label: string; tone: 'lime' | 'blue' | 'violet' | 'amber'; count: number }

function EvidenceDonut({ items, total }: { items: EvidenceMixItem[]; total: number }) {
  const radius = 43
  const circumference = 2 * Math.PI * radius
  const colours: Record<EvidenceMixItem['tone'], string> = {
    lime: '#a5d66a', blue: '#76add1', violet: '#ad8bd1', amber: '#c5a365',
  }
  let offset = 0
  return <section className="xray-chart-card evidence-donut-card">
    <div className="section-subhead"><b>EVIDENCE SOURCE MIX</b><span>{total} SOURCE LINKS</span></div>
    {total ? <div className="evidence-donut-layout">
      <svg className="evidence-donut" viewBox="0 0 120 120" role="img" aria-label={`Evidence source breakdown across ${total} claim to source links`}>
        <circle cx="60" cy="60" r={radius} fill="none" stroke="#28312c" strokeWidth="13" />
        {items.filter(item => item.count > 0).map(item => {
          const length = item.count / total * circumference
          const currentOffset = offset
          offset += length
          return <circle key={item.label} cx="60" cy="60" r={radius} fill="none" stroke={colours[item.tone]} strokeWidth="13" strokeDasharray={`${length} ${circumference - length}`} strokeDashoffset={-currentOffset} transform="rotate(-90 60 60)" />
        })}
        <text x="60" y="57" textAnchor="middle" className="donut-total">{total}</text>
        <text x="60" y="71" textAnchor="middle" className="donut-caption">SOURCE LINKS</text>
      </svg>
      <div className="evidence-donut-legend">{items.map(item => <div key={item.label}><span><i className={item.tone}/>{item.label}</span><b>{item.count}</b></div>)}</div>
    </div> : <p className="chart-empty">No evidence-source links were returned for this analysis.</p>}
    <p className="chart-footnote">A claim supported by multiple modalities contributes one link to each applicable source category. This is not a count of unique claims.</p>
  </section>
}

function DimensionProfile({ dimensions }: { dimensions: Record<string, { score: number; rationale: string }> }) {
  const groups = [
    { label: 'Messaging', tone: 'blue', match: /hook|value|audience|problem/i },
    { label: 'Emotion', tone: 'violet', match: /emotion|appeal/i },
    { label: 'Conversion path', tone: 'amber', match: /offer|cta|conversion/i },
    { label: 'Execution', tone: 'lime', match: /visual|execution|production|format|edit|design/i },
  ] as const
  const rows = groups.map(group => {
    const values = Object.entries(dimensions).filter(([key]) => group.label === 'Execution' ? !groups.slice(0, 3).some(other => other.match.test(key)) : group.match.test(key)).map(([, value]) => value.score).filter(score => Number.isFinite(score))
    return { label: group.label, tone: group.tone, score: values.length ? values.reduce((a, b) => a + b, 0) / values.length : null, count: values.length }
  })
  return <section className="xray-chart-card dimension-profile-card">
    <div className="section-subhead"><b>CREATIVE PROFILE</b><span>AVERAGE OF RETURNED SCORES · 0–5</span></div>
    <div className="profile-bars">{rows.map(row => <div className="profile-bar-row" key={row.label}>
      <div><span>{row.label}</span><b>{row.score === null ? 'N/A' : row.score.toFixed(1)}</b></div>
      <div className="profile-track"><i className={`profile-${row.tone}`} style={{ width: `${row.score === null ? 0 : row.score / 5 * 100}%` }} /></div>
      <small>{row.count ? `${row.count} dimensions included` : 'No returned dimensions'}</small>
    </div>)}</div>
    <p className="chart-footnote">Grouped averages are descriptive summaries of the model's creative rubric, not predicted ad performance.</p>
  </section>
}

type TimelineEvent = NonNullable<Analysis['result']['timeline']>[number]

type StoryboardItem = {
  id: string
  timestamp_seconds: number
  end_seconds: number
  title: string
  description: string
  observation: FrameObservation | null
}

function VideoStoryboard({ src, events, frameObservations, onJump }: {
  src: string
  events: TimelineEvent[]
  frameObservations: FrameObservation[]
  onJump: (seconds: number) => void
}) {
  const items = useMemo<StoryboardItem[]>(() => {
    if (frameObservations.length) {
      return frameObservations.slice(0, 8).map(frame => ({
        id: frame.frame_id,
        timestamp_seconds: frame.timestamp_seconds,
        end_seconds: frame.timestamp_seconds,
        title: frame.frame_id,
        description: frame.scene_description || 'No confident frame description returned.',
        observation: frame,
      }))
    }
    return events.slice(0, 8).map((event, index) => ({
      id: `scene-${index + 1}`,
      timestamp_seconds: event.start_seconds + Math.min(0.25, Math.max(0, (event.end_seconds - event.start_seconds) / 4)),
      end_seconds: event.end_seconds,
      title: titleCase(event.event_type),
      description: event.visual_description || 'No confident visual description returned.',
      observation: null,
    }))
  }, [events, frameObservations])

  const [frames, setFrames] = useState<Array<{ item: StoryboardItem; image: string }>>([])
  const [state, setState] = useState<'loading' | 'ready' | 'unavailable'>('loading')
  const [selectedId, setSelectedId] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    setFrames([])
    setSelectedId(null)
    setState('loading')
    if (!src || !items.length) {
      setState('unavailable')
      return
    }

    async function captureFrames() {
      const video = document.createElement('video')
      video.crossOrigin = 'use-credentials'
      video.muted = true
      video.playsInline = true
      video.preload = 'auto'

      const waitForMetadata = new Promise<void>((resolve, reject) => {
        const timeout = window.setTimeout(() => reject(new Error('Video metadata timed out')), 15000)
        video.addEventListener('loadedmetadata', () => { window.clearTimeout(timeout); resolve() }, { once: true })
        video.addEventListener('error', () => { window.clearTimeout(timeout); reject(new Error('Video could not be loaded for storyboard capture')) }, { once: true })
      })

      try {
        video.src = src
        video.load()
        await waitForMetadata
        if (!video.videoWidth || !video.videoHeight || !Number.isFinite(video.duration)) throw new Error('Video dimensions are unavailable')

        const canvas = document.createElement('canvas')
        const width = Math.min(480, video.videoWidth)
        const height = Math.max(1, Math.round(width * video.videoHeight / video.videoWidth))
        canvas.width = width
        canvas.height = height
        const context = canvas.getContext('2d')
        if (!context) throw new Error('Canvas is unavailable')

        const captured: Array<{ item: StoryboardItem; image: string }> = []
        for (const item of items) {
          if (cancelled) break
          const timestamp = Math.max(0, Math.min(item.timestamp_seconds, Math.max(0, video.duration - 0.05)))
          if (Math.abs(video.currentTime - timestamp) > 0.04) {
            await new Promise<void>((resolve, reject) => {
              const timeout = window.setTimeout(() => reject(new Error('Video frame seek timed out')), 5000)
              video.addEventListener('seeked', () => { window.clearTimeout(timeout); resolve() }, { once: true })
              video.addEventListener('error', () => { window.clearTimeout(timeout); reject(new Error('Video frame seek failed')) }, { once: true })
              video.currentTime = timestamp
            })
          }
          context.drawImage(video, 0, 0, width, height)
          captured.push({ item, image: canvas.toDataURL('image/jpeg', 0.78) })
          if (!cancelled) {
            setFrames([...captured])
            setSelectedId(current => current || item.id)
          }
        }
        if (!cancelled) setState(captured.length ? 'ready' : 'unavailable')
      } catch {
        if (!cancelled) setState('unavailable')
      } finally {
        video.pause()
        video.removeAttribute('src')
        video.load()
      }
    }

    void captureFrames()
    return () => { cancelled = true }
  }, [src, items])

  const selected = frames.find(frame => frame.item.id === selectedId) || frames[0]
  const observation = selected?.item.observation

  return <section className="video-storyboard">
    <div className="section-subhead"><b>FRAME STORYBOARD</b><span>{frames.length ? `${frames.length} SOURCE-TIMESTAMP PREVIEWS` : state === 'loading' ? 'PREPARING FRAME PREVIEWS' : 'FRAME PREVIEW UNAVAILABLE'}</span></div>
    {frames.length ? <>
      <div className="storyboard-grid">{frames.map(({ item, image }) => <button className={`storyboard-frame ${selected?.item.id === item.id ? 'active' : ''}`} type="button" key={item.id} onClick={() => { setSelectedId(item.id); onJump(item.timestamp_seconds) }} aria-pressed={selected?.item.id === item.id}>
        <img src={image} alt={`Source video frame at ${item.timestamp_seconds.toFixed(2)} seconds`} loading="lazy" />
        <span className="storyboard-time">{item.title} · {item.timestamp_seconds.toFixed(2)}s</span>
        <small>{item.description}</small>
      </button>)}</div>
      <div className="storyboard-observation" aria-live="polite">
        <div className="storyboard-observation-head"><b>{observation ? `FRAME ${observation.frame_id} · VISUAL OBSERVATION` : 'SELECTED SCENE · VISUAL PREVIEW'}</b><span>{observation?.confidence ? `${observation.confidence.toUpperCase()} CONFIDENCE` : 'TIMESTAMP LINKED'}</span></div>
        <p>{observation?.scene_description || selected?.item.description || 'No frame-level description is available.'}</p>
        {observation?.visible_subjects?.length ? <div><small>VISIBLE SUBJECTS</small><span>{observation.visible_subjects.join(' · ')}</span></div> : null}
        {observation?.product_visibility ? <div><small>PRODUCT VISIBILITY</small><span>{observation.product_visibility}</span></div> : null}
        {observation?.setting ? <div><small>SETTING</small><span>{observation.setting}</span></div> : null}
        {observation?.visual_elements?.length ? <div><small>VISUAL ELEMENTS</small><span>{observation.visual_elements.join(' · ')}</span></div> : null}
        {observation?.on_screen_text?.length ? <div><small>ON-SCREEN TEXT · MODEL OBSERVATION</small><span>{observation.on_screen_text.join(' · ')}</span></div> : null}
        {observation?.brand_visibility ? <div><small>BRAND VISIBILITY</small><span>{observation.brand_visibility}</span></div> : null}
        {observation?.composition ? <div><small>COMPOSITION</small><span>{observation.composition}</span></div> : null}
        {observation?.visual_style ? <div><small>VISUAL STYLE</small><span>{observation.visual_style}</span></div> : null}
        {observation?.change_from_previous ? <div><small>CHANGE FROM PREVIOUS FRAME</small><span>{observation.change_from_previous}</span></div> : null}
        {!!observation?.limitations?.length ? <div className="storyboard-limitations"><small>LIMITATIONS</small><span>{observation.limitations.join(' · ')}</span></div> : null}
        <button className="timeline-jump" type="button" onClick={() => selected && onJump(selected.item.timestamp_seconds)}>Seek video to {selected?.item.timestamp_seconds.toFixed(2)}s <ArrowUpRight size={12}/></button>
      </div>
    </> : <p className="storyboard-status">{state === 'loading' ? 'Generating source-frame previews locally at the analysis timestamps. The original media is not modified or uploaded again.' : 'Frame previews could not be generated in this browser. The timestamped scene list remains available below.'}</p>}
  </section>
}

function ProductApp({ identity, onSignOut, onSwitchToDemo, demoMode = false }: { identity: UserIdentity; onSignOut: () => Promise<void>; onSwitchToDemo: () => Promise<void>; demoMode?: boolean }){
 const [ads,setAds]=useState<Ad[]>(demoMode ? DEMO_ADS : [])
 const [selected,setSelected]=useState<number|null>(demoMode ? DEMO_ADS[0]?.id ?? null : null)
 const [analysis,setAnalysis]=useState<Analysis|null>(demoMode ? DEMO_ANALYSES[0] ?? null : null)
 const [libraryRecords,setLibraryRecords]=useState<Array<{ad:Ad;analysis:Analysis}>>(demoMode ? DEMO_RECORDS : [])
 const [busy,setBusy]=useState(false),[uploading,setUploading]=useState(false),[error,setError]=useState(''),[notice,setNotice]=useState('')
 const [query,setQuery]=useState(''),[section,setSection]=useState('Creative X-Ray')
 const [hasMedia,setHasMedia]=useState(false),[mediaMeta,setMediaMeta]=useState<import('../lib/api').MediaMeta|null>(null)
 const [importOpen,setImportOpen]=useState(false),[copyOpen,setCopyOpen]=useState(false),[savingCopy,setSavingCopy]=useState(false)
 const [workspaces,setWorkspaces]=useState<Workspace[]>(demoMode ? [DEMO_WORKSPACE] : []),[workspaceId,setWorkspaceId]=useState<number|null>(demoMode ? 0 : null)
 const [workspaceMenuOpen,setWorkspaceMenuOpen]=useState(false),[userMenuOpen,setUserMenuOpen]=useState(false),[workspaceManageOpen,setWorkspaceManageOpen]=useState(false)
 const [job,setJob]=useState<AnalysisJob|null>(null),[scanElapsed,setScanElapsed]=useState(0),[healthState,setHealthState]=useState(demoMode ? 'DEMO' : 'NOT CHECKED')
 const videoRef = useRef<HTMLVideoElement | null>(null)
 const ad=ads.find(a=>a.id===selected)||null
 const currentWorkspace=workspaces.find(workspace=>workspace.id===workspaceId)||null
 const filtered=useMemo(()=>ads.filter(a=>`${a.page_name||''} ${a.source_ad_id} ${a.ad_text||''}`.toLowerCase().includes(query.toLowerCase())),[ads,query])
 async function refresh(targetWorkspaceId=workspaceId){
   if (demoMode) { setNotice('Demo mode is read-only. Sign in to load your saved workspace.'); return }
   setError('')
   try{
     const [data, workspaceRows]=await Promise.all([api.listAds(targetWorkspaceId ?? undefined),api.workspaces()])
     setAds(data)
     setWorkspaces(workspaceRows)
     setSelected(current => data.some(item=>item.id===current) ? current : (data[0]?.id ?? null))
   }catch(e){setError(e instanceof Error?e.message:'Could not load ads')}
 }
 useEffect(()=>{
   if (demoMode) return
   let active=true
   api.workspaces().then(list=>{
     if(!active)return
     setWorkspaces(list)
     const stored=Number(localStorage.getItem('adpulse.workspaceId'))
     const preferred=list.find(item=>item.id===stored)||list.find(item=>item.is_default)||list[0]
     setWorkspaceId(preferred?.id??null)
   }).catch(e=>setError(e instanceof Error?e.message:'Could not load workspaces'))
   return()=>{active=false}
 },[])
 useEffect(()=>{
   if(demoMode || workspaceId===null)return
   localStorage.setItem('adpulse.workspaceId',String(workspaceId))
   setSelected(null);setAnalysis(null);setJob(null);setHasMedia(false);setMediaMeta(null)
   refresh(workspaceId)
 },[workspaceId])
 useEffect(()=>{
   if (demoMode) {
     const sample = DEMO_ANALYSES.find(item => item.ad_id === selected) || null
     setAnalysis(sample)
     setJob(null); setHasMedia(false); setMediaMeta(null)
     return
   }
   if(selected!==null){
     setJob(null);setAnalysis(null);setHasMedia(false);setMediaMeta(null)
     let active=true
     Promise.all([api.analyses(selected), api.latestAnalysisJob(selected).catch(() => null)]).then(([saved, latestJob])=>{
       if(!active)return
       const jobResult = latestJob?.analysis_id ? saved.find(item => item.id === latestJob.analysis_id) : undefined
       const currentAnalysis = jobResult || saved[0] || null
       setAnalysis(currentAnalysis)
       setJob(latestJob)
       if(latestJob?.status === 'failed') setError(latestJob.error || 'The latest analysis job failed.')
       else if(latestJob && (latestJob.status === 'queued' || latestJob.status === 'running')) setNotice(`Analysis job is still ${latestJob.status}. Use Check status to resume monitoring without creating a new job.`)
       const metadataRequest = currentAnalysis?.media_asset_id
         ? api.mediaMetaForAnalysis(selected, currentAnalysis.id)
         : api.mediaMeta(selected)
       metadataRequest.then(meta=>{if(active){setHasMedia(true);setMediaMeta(meta)}})
         .catch(()=>{if(active){setHasMedia(false);setMediaMeta(null)}})
     }).catch(e=>{if(active)setError(e instanceof Error?e.message:'Could not load analysis or job status')})
     return()=>{active=false}
   }
 },[selected])
 useEffect(()=>{
   if (demoMode) { setLibraryRecords(DEMO_RECORDS); return }
   let active=true
   async function loadLibraryAnalyses(){
     if(!ads.length){setLibraryRecords([]);return}
     const groups=await Promise.all(ads.map(async item=>{try{return (await api.analyses(item.id)).map(saved=>({ad:item,analysis:saved}))}catch{return []}}))
     if(active)setLibraryRecords(groups.flat())
   }
   loadLibraryAnalyses()
   return()=>{active=false}
 },[ads])
 useEffect(()=>{
   if(!busy)return
   const timer=window.setInterval(()=>setScanElapsed(value=>value+1),1000)
   return()=>window.clearInterval(timer)
 },[busy])
 async function handleMetaImported(result:MetaAdImportResult){if(demoMode)return;setImportOpen(false);setNotice(result.message);await refresh(workspaceId??undefined);setSelected(result.ad.id)}
 async function handleCopySave(values:AdCopyValues){if(demoMode){setNotice('Demo mode is read-only. Sign in to edit ad copy.');return}if(!selected)return;setSavingCopy(true);setError('');try{await api.updateAd(selected,values);await refresh();setNotice('Captured ad copy saved as a new source observation.');setCopyOpen(false)}catch(e){setError(e instanceof Error?e.message:'Could not save captured copy')}finally{setSavingCopy(false)}}
 async function createWorkspace(name:string){
   if(demoMode){setNotice('Demo mode is read-only.');return}
   const created=await api.createWorkspace(name)
   setWorkspaces(current=>[...current,created])
   setWorkspaceId(created.id)
 }
 async function renameWorkspace(id:number,name:string){
   if(demoMode){setNotice('Demo mode is read-only.');return}
   const updated=await api.updateWorkspace(id,{name})
   setWorkspaces(current=>current.map(item=>item.id===id?updated:item))
 }
 async function archiveWorkspace(workspace:Workspace){
   if(demoMode){setNotice('Demo mode is read-only.');return}
   await api.archiveWorkspace(workspace.id)
   const next=workspaces.find(item=>item.is_default)
   const latest=await api.workspaces()
   setWorkspaces(latest)
   if(workspace.id===workspaceId)setWorkspaceId(next?.id??latest[0]?.id??null)
 }
 function exportWorkspace(){
   const snapshot={exported_at:new Date().toISOString(),workspace:currentWorkspace,ads,analyses:libraryRecords.map(item=>({ad_id:item.ad.id,analysis:item.analysis}))}
   const blob=new Blob([JSON.stringify(snapshot,null,2)],{type:'application/json'})
   const url=URL.createObjectURL(blob)
   const anchor=document.createElement('a')
   anchor.href=url;anchor.download=`adpulse-${(currentWorkspace?.name||'workspace').toLowerCase().replace(/[^a-z0-9]+/g,'-')}-export.json`
   anchor.click();URL.revokeObjectURL(url);setUserMenuOpen(false);setNotice('Workspace data export prepared. Uploaded media files are not included.')
 }
 async function checkApi(showFeedback = true){
   if(demoMode){setHealthState('DEMO');setNotice('Demo mode does not connect to the API.');setUserMenuOpen(false);return}
   let apiReachable = false
   try {
     await api.health()
     apiReachable = true
     const readiness = await api.readiness()
     if (readiness.status.toLowerCase() === 'ready') {
       setHealthState('READY')
       if (showFeedback) {
         setNotice('API and database readiness checks passed. Worker status is not included in this check.')
         setError('')
       }
     } else {
       setHealthState('DB NOT READY')
       setError('The API is reachable, but database readiness has not passed.')
     }
   } catch {
     if (apiReachable) {
       setHealthState('DB NOT READY')
       setError('The API is reachable, but the database readiness check failed.')
     } else {
       setHealthState('OFFLINE')
       setError('The ADPULSE API health endpoint did not respond.')
     }
   }
   if (showFeedback) setUserMenuOpen(false)
 }
 useEffect(() => { if (!demoMode) void checkApi(false) }, [demoMode])
 async function upload(file?:File){if(demoMode){setNotice('Demo mode is read-only. Sign in to upload creative media.');return}if(!file||!selected)return;setUploading(true);setError('');try{const meta=await api.upload(selected,file) as import('../lib/api').MediaMeta;setHasMedia(true);setMediaMeta(meta);setNotice('Creative media attached to this ad.');}catch(e){setError(e instanceof Error?e.message:'Upload failed')}finally{setUploading(false)}}
 async function runAnalysis(){
   if(demoMode){setNotice('Demo mode uses sample data. Sign in to run a live X-Ray.');return}
   if(!selected||busy)return
   setBusy(true);setScanElapsed(0);setError('');setNotice('')
   try{
     // Resume an existing queued/running job instead of creating another request.
     let current = job && (job.status === 'queued' || job.status === 'running')
       ? job
       : await api.startAnalysis(selected)
     setJob(current)
     const statusCheckDeadline = Date.now() + 5 * 60 * 1000
     while(current.status==='queued'||current.status==='running'){
       if(Date.now() >= statusCheckDeadline){
         setNotice('The analysis is still running in the background. Status polling paused after five minutes; use “Check status” to resume without creating another job.')
         return
       }
       await new Promise(resolve=>window.setTimeout(resolve,1500))
       current=await api.analysisJob(current.id)
       setJob(current)
     }
     if(current.status==='failed')throw new Error(current.error||'Analysis failed. No result was saved.')
     const saved=await api.analyses(selected)
     const completed=saved.find(item=>item.id===current.analysis_id)||saved[0]
     if(!completed)throw new Error('The job completed but no saved analysis could be retrieved.')
     setAnalysis(completed)
     if(ad)setLibraryRecords(existing=>[...existing.filter(item=>item.analysis.id!==completed.id),{ad,analysis:completed}])
     setNotice('Analysis saved with source-linked evidence.')
   }catch(e){setError(e instanceof Error?e.message:'Analysis failed')}
   finally{setBusy(false)}
 }
 const result=analysis?.result
const jobActive = job?.status === 'queued' || job?.status === 'running'
const video = result?.video_analysis as (
  Record<string, unknown> & {
    timeline?: NonNullable<Analysis['result']['timeline']>
    transcript?: NonNullable<Analysis['result']['transcript']>
  }
) | null | undefined
const timeline = video?.timeline?.length ? video.timeline : result?.timeline
const storyboardEvents = useMemo(() => timeline || [], [timeline])
const frameObservations = useMemo(() => result?.frame_observations || [], [result])
const transcript = video?.transcript?.length ? video.transcript : result?.transcript
const evidenceItems = result?.evidence || []
const evidenceHas = (item: NonNullable<typeof evidenceItems>[number], source: string) =>
  [item.source, ...(item.source_refs || [])].some(value => value.toLowerCase().split(/[+,]/).map(part => part.trim()).includes(source))
const evidenceSourceMix = [
  { label: 'Visual', tone: 'lime', count: evidenceItems.filter(item => evidenceHas(item, 'visual') || evidenceHas(item, 'video') || evidenceHas(item, 'image')).length },
  { label: 'Audio', tone: 'blue', count: evidenceItems.filter(item => evidenceHas(item, 'audio') || evidenceHas(item, 'transcript')).length },
  { label: 'Captured copy', tone: 'violet', count: evidenceItems.filter(item => evidenceHas(item, 'ad_copy') || evidenceHas(item, 'copy')).length },
  { label: 'Other', tone: 'amber', count: evidenceItems.filter(item => !['visual','video','image','audio','transcript','ad_copy','copy'].some(source => evidenceHas(item, source))).length },
]
const evidenceSourceTotal = evidenceSourceMix.reduce((sum, item) => sum + item.count, 0)
 return <div className="shell">
  <aside className="sidebar"><div className="brand"><div className="brand-mark"><Activity size={19}/></div><div><b>ADPULSE</b><span>CREATIVE INTELLIGENCE</span></div><button className="icon-btn mobile-menu" aria-label="Open sidebar menu" onClick={()=>{setUserMenuOpen(open=>!open);setWorkspaceMenuOpen(false)}}><Menu size={18}/></button></div>
   <div className="workspace"><span className="eyebrow">WORKSPACE</span><button className="workspace-select" onClick={()=>{setWorkspaceMenuOpen(open=>!open);setUserMenuOpen(false)}} disabled={busy} aria-expanded={workspaceMenuOpen}><div className="workspace-avatar">{(currentWorkspace?.name||'A').slice(0,1).toUpperCase()}</div><div><b>{currentWorkspace?.name||'Loading workspaces…'}</b><small>{currentWorkspace?.ad_count??ads.length} creatives · {demoMode ? 'illustrative sample' : 'workspace data'}</small></div><ChevronDown size={15}/></button>{workspaceMenuOpen&&<div className="workspace-dropdown">{workspaces.map(item=><button key={item.id} className={item.id===workspaceId?'selected':''} onClick={()=>{setWorkspaceId(item.id);setWorkspaceMenuOpen(false)}}><span className="workspace-avatar">{item.name.slice(0,1).toUpperCase()}</span><span><b>{item.name}</b><small>{item.ad_count} ads</small></span>{item.id===workspaceId&&<CheckCircle2 size={14}/>}</button>)}<div className="dropdown-divider"/>{!demoMode&&<button className="workspace-manage-trigger" onClick={()=>{setWorkspaceManageOpen(true);setWorkspaceMenuOpen(false)}}><Plus size={14}/> Manage workspaces</button>}</div>}</div>
   <span className="eyebrow nav-label">ANALYSIS SUITE</span><nav>{nav.map(item=><button key={item.name} className={`nav-item ${section===item.name?'active':''}`} title={item.name} aria-label={item.name} onClick={()=>setSection(item.name)}><item.icon size={17}/><span>{item.name}</span>{item.name==='Creative X-Ray'&&<i/>}</button>)}</nav>
   <div className="sidebar-bottom"><div className="status-line"><span className={`status-dot ${healthState==='OFFLINE'?'offline':healthState==='DB NOT READY'?'degraded':''}`}/> API + database <b>{healthState}</b></div><div className="help"><CircleHelp size={16}/><span>Evidence before opinions.</span></div><div className="user"><div className="user-avatar">{identity.email.slice(0,1).toUpperCase()}</div><div><b>{identity.email}</b><small>{identity.organization.name} · {identity.role}</small></div><button className="user-menu-button" aria-label="Open workspace menu" aria-expanded={userMenuOpen} onClick={()=>{setUserMenuOpen(open=>!open);setWorkspaceMenuOpen(false)}}><Menu size={17}/></button></div>{userMenuOpen&&<div className="sidebar-popover"><span className="menu-section-label">SWITCH WORKSPACE</span>{workspaces.map(item=><button className={item.id===workspaceId?'menu-workspace-active':''} key={item.id} onClick={()=>{setWorkspaceId(item.id);setUserMenuOpen(false)}}><span className="workspace-avatar menu-workspace-avatar">{item.name.slice(0,1).toUpperCase()}</span><span className="menu-workspace-name">{item.name}</span>{item.id===workspaceId&&<CheckCircle2 size={14}/>}</button>)}<div className="dropdown-divider"/>{!demoMode&&<button onClick={()=>{void onSwitchToDemo();setUserMenuOpen(false)}}><Sparkles size={14}/> Explore demo workspace</button>}{!demoMode&&<button onClick={()=>{setWorkspaceManageOpen(true);setUserMenuOpen(false)}}><Layers3 size={14}/> Manage workspaces</button>}<button onClick={exportWorkspace}><Download size={14}/> Export workspace data</button><button onClick={()=>void checkApi()}><Activity size={14}/> Check API + database readiness</button><button onClick={onSignOut}><X size={14}/> {demoMode?'Exit demo':'Sign out'}</button></div>}</div>
  </aside>
  <main className="main"><header className="topbar"><div className="crumb">AD LIBRARY <ChevronRight size={13}/> <b>{section.toUpperCase()}</b></div><div className="top-actions"><button className="secondary-btn import-trigger" onClick={()=>setImportOpen(true)} disabled={demoMode} title={demoMode?'Sign in to import ads':'Import an ad from Meta Ad Library' }><Plus size={14}/> Import Meta ad</button>{demoMode&&<span className="demo-mode-pill">INTERACTIVE SAMPLE DEMO</span>}<span className={`live-pill ${healthState==='OFFLINE'?'offline':healthState==='DB NOT READY'?'degraded':healthState==='NOT CHECKED'?'unknown':''}`}><span/> {demoMode?'SAMPLE DATA':healthState==='READY'?'API + DB READY':healthState==='DB NOT READY'?'API REACHABLE · DB NOT READY':healthState==='OFFLINE'?'API OFFLINE':'API NOT CHECKED'}</span><button className="icon-btn" onClick={()=>refresh()} title="Refresh ads"><RefreshCw size={16}/></button><div className="top-avatar">A</div></div></header>
   <div className="content"><div className="page-heading"><div><div className="eyebrow accent">INTELLIGENCE / 0{Math.max(1,nav.findIndex(item=>item.name===section)+1)} — {section.toUpperCase()}</div><h1>{section==='Creative X-Ray'?<>Creative <em>X-Ray</em></>:<em>{section}</em>}<span className="heading-dot">.</span></h1><p>{section==='Creative X-Ray'?'Deconstruct what an ad is saying, how it says it, and what the evidence actually supports.':section==='Overview'?'A live view of the captured ad library and persisted intelligence.':section==='Creative Genome'?'Fingerprint messaging, creative format and emotional patterns across saved analyses.':section==='White-Space Radar'?'Compare imported messaging with product facts you document and source.':section==='Experiment Forge'?'Turn observed gaps into controlled, measurable creative experiments.':'Challenge evidence interpretation before it becomes a strategic claim.'}</p></div><div className="heading-meta"><span>ANALYSIS STATUS</span><b><span className={`green-dot ${job?.status==='failed'?'dot-failed':''}`}/> {busy || job?.status==='running' ? 'RUNNING' : job?.status==='queued' ? 'QUEUED' : job?.status==='failed' ? 'LAST ATTEMPT FAILED' : job?.status==='completed' ? 'COMPLETE' : analysis ? 'SAVED RESULT' : (demoMode ? 'DEMO SAMPLE' : 'NOT ANALYSED')}</b><small>{analysis?.model_name ? `Model · ${analysis.model_name} · ` : ''}Evidence-first · v1.6.0</small></div></div>
   {error&&<div className="alert error"><X size={16}/>{error}<button onClick={()=>setError('')}>Dismiss</button></div>}{notice&&<div className="alert success"><BadgeCheck size={16}/>{notice}<button onClick={()=>setNotice('')}>Dismiss</button></div>}{importOpen&&workspaceId!==null&&<MetaImportDialog workspaceId={workspaceId} onClose={()=>setImportOpen(false)} onImported={handleMetaImported}/>}{copyOpen&&ad&&<AdCopyDialog ad={ad} busy={savingCopy} onClose={()=>setCopyOpen(false)} onSave={handleCopySave}/>}{workspaceManageOpen&&workspaceId!==null&&<WorkspaceDialog workspaces={workspaces} activeWorkspaceId={workspaceId} busy={busy} onClose={()=>setWorkspaceManageOpen(false)} onCreate={createWorkspace} onRename={renameWorkspace} onArchive={archiveWorkspace}/>}
   {section!=='Creative X-Ray'&&<IntelligenceModules moduleName={section} records={libraryRecords} selectedAd={ad} selectedAnalysis={(analysis?.ad_id===selected?analysis:null)||libraryRecords.find(item=>item.ad.id===selected)?.analysis||null} ads={ads} workspaceId={workspaceId} demoMode={demoMode} onSelectAd={id=>{setSelected(id);setSection('Creative X-Ray')}}/> }
   {section==='Creative X-Ray'&&<div className="workspace-grid"><section className="library-panel"><div className="panel-head"><div><span className="eyebrow">SOURCE MATERIAL</span><h2>Ad library <span>{ads.length.toString().padStart(2,'0')}</span></h2></div><button className="icon-btn" onClick={()=>refresh()}><RefreshCw size={15}/></button></div><div className="search-box"><Search size={15}/><input placeholder="Find an ad or page..." value={query} onChange={e=>setQuery(e.target.value)}/><kbd>⌘ K</kbd></div><div className="ad-list">{filtered.map(item=><button key={item.id} className={`ad-row ${selected===item.id?'selected':''}`} onClick={()=>setSelected(item.id)} disabled={busy}><div className="ad-thumb"><FileImage size={18}/></div><div className="ad-row-copy"><b>{item.page_name||'Unnamed advertiser'}</b><span>{item.headline||item.ad_text||`Ad ${item.source_ad_id}`}</span><small>ID · {item.source_ad_id}</small></div><ChevronRight size={15}/></button>)}{!filtered.length&&<div className="empty-list">{ads.length?'No ads match this search.':'No ads in this workspace yet. Import a Meta Ad Library link to begin.'}</div>}</div><div className="library-foot"><span><span className="green-dot"/> {ads.length} records indexed</span><span>LIVE DATA</span></div></section>
   <section className="analysis-panel">{!ad?<div className="empty-state"><div className="empty-orbit"><Layers3/></div><h2>Your next insight starts here.</h2><p>Import a Meta Ad Library link or attach an original creative to begin analysis.</p></div>:<><div className="selected-head"><div><span className="eyebrow">SELECTED CREATIVE <span className="tiny-dot">/</span> #{ad.id.toString().padStart(4,'0')}</span><h2>{ad.page_name||'Unnamed advertiser'}</h2><div className="ad-meta"><span>{ad.media_type||'MEDIA UNKNOWN'}</span><span>·</span><span>{ad.source.toUpperCase()} SOURCE</span><span>·</span><span>{ad.source_ad_id}</span>{ad.source_url&&<a className="source-link" href={ad.source_url} target="_blank" rel="noopener noreferrer">Open original ad <ArrowUpRight size={11}/></a>}</div></div><div className="actions">{!demoMode&&<><button className="secondary-btn" onClick={()=>setCopyOpen(true)}>Edit captured copy</button><label className="secondary-btn upload-btn"><Upload size={15}/>{uploading?'Uploading…':hasMedia?'Replace media':'Add media'}<input type="file" accept="image/jpeg,image/png,image/webp,video/mp4" hidden onChange={e=>upload(e.target.files?.[0])}/></label></>}<button className="primary-btn" onClick={runAnalysis} disabled={demoMode||busy||(!ad.ad_text&&!ad.headline&&!ad.description&&!ad.call_to_action&&!hasMedia)}>{busy?<LoaderCircle className="spin" size={15}/>:<Sparkles size={15}/>} {demoMode?'Live X-Ray locked':busy?'Analysing…':'Run X-Ray'}</button></div></div>
   <div className="creative-grid"><div className="creative-preview"><div className="preview-top"><span>ORIGINAL CREATIVE</span><span>{hasMedia?(mediaMeta?.media_kind==='video'?'VIDEO ASSET ATTACHED':'IMAGE ASSET ATTACHED'):'NO MEDIA ASSET'}</span></div>{hasMedia?(mediaMeta?.media_kind==='video'?<video ref={videoRef} className="creative-video" src={`${analysis?.media_asset_id != null && analysis ? api.mediaForAnalysis(ad.id, analysis.id) : api.media(ad.id)}?v=${analysis?.id||0}`} controls playsInline preload="metadata"/>:<img src={`${analysis?.media_asset_id != null && analysis ? api.mediaForAnalysis(ad.id, analysis.id) : api.media(ad.id)}?v=${analysis?.id||0}`} alt="Uploaded ad creative"/>):<div className="preview-empty"><div className="image-outline"><FileImage size={26}/></div><b>Creative media not attached</b><span>Upload the original image or MP4 video for creative analysis.</span>{!demoMode&&<label className="upload-cta"><Plus size={14}/> Attach media<input type="file" accept="image/jpeg,image/png,image/webp,video/mp4" hidden onChange={e=>upload(e.target.files?.[0])}/></label>}</div>}<div className="preview-copy"><span className="eyebrow">CAPTURED SOURCE FIELDS · {ad.source.toUpperCase()}</span><div className="copy-field"><b>PRIMARY TEXT</b><p>{ad.ad_text||'Not supplied in the source record.'}</p></div><div className="copy-field"><b>HEADLINE</b><p>{ad.headline||'Not supplied in the source record.'}</p></div><div className="copy-field"><b>DESCRIPTION</b><p>{ad.description||'Not supplied in the source record.'}</p></div><div className="cta-line"><b>CTA METADATA</b><span>{ad.call_to_action||'Not supplied in the source record.'}</span></div><small className="source-field-note">These are imported or manually captured fields. On-screen text and spoken dialogue are model-extracted separately in the video breakdown; a spoken CTA is not the same as platform CTA metadata.</small></div></div>
   <div className="insights"><div className="insight-header"><div><span className="eyebrow">ANALYSIS OUTPUT</span><h3>{busy&&analysis?'Previous diagnosis · updating':analysis?'Creative diagnosis':'Awaiting analysis'}</h3></div>{analysis&&<span className="confidence">{result?.confidence?.toUpperCase()} CONFIDENCE</span>}</div>{busy&&<ScanProgress job={job} elapsed={scanElapsed}/>}{(busy||jobActive||job?.status==='failed')&&analysis&&<div className="previous-analysis-note"><b>LAST SAVED RESULT · NOT THE CURRENT JOB RESULT</b><span>{job?.status==='failed'?'The latest analysis attempt failed. This is the previously saved report.':jobActive?'A newer analysis job is queued or running. This report is from ': 'A new analysis is running. This report is from '}{(jobActive||busy)&&new Date(analysis.created_at).toLocaleString()}{(jobActive||busy)&&' and will update only after the new result is saved.'}</span></div>}{job?.status==='failed'&&<div className="job-failure"><b>Analysis did not complete</b><p>{job.error||'No analysis was saved.'}</p></div>}{!busy&&(job?.status==='queued'||job?.status==='running')&&<div className="job-resume"><div><b>{job.status==='queued'?'Waiting for an analysis worker':'Analysis is still running'}</b><p>{job.message||'The job remains active in the background.'} Check worker status if it stays queued.</p></div><button className="secondary-btn" onClick={runAnalysis}>Check status <RefreshCw size={13}/></button></div>}{analysis?<><div className="score-card"><div><span className="eyebrow">CREATIVE ASSESSMENT</span><div className="assessment-title">Qualitative source review</div><span className="score-note">This is an evidence-led creative interpretation, not a single precision score or a prediction of campaign performance.</span></div><div className="assessment-count"><b>{evidenceItems.length}</b><small>Evidence items</small></div></div><div className="summary-block"><span className="eyebrow">EXECUTIVE READ</span><p>{result?.summary}</p></div>{(result?.creative_format||result?.hook_type||result?.primary_message||result?.value_proposition||result?.emotional_angle||result?.target_audience)&&<section className="creative-dna"><div className="creative-dna-head"><b>CREATIVE DNA</b><span>MODEL-GENERATED PROFILE</span></div><div className="creative-dna-grid">{[['FORMAT',result?.creative_format],['HOOK PATTERN',result?.hook_type],['CORE MESSAGE',result?.primary_message],['VALUE PROPOSITION',result?.value_proposition],['EMOTIONAL ANGLE · INFERENCE',result?.emotional_angle],['AUDIENCE · HYPOTHESIS',result?.target_audience]].filter(([,value])=>Boolean(value)).map(([label,value])=><div className="creative-dna-item" key={String(label)}><span>{label}</span><p>{value}</p></div>)}</div><small>Qualitative profile derived from the supplied creative. Emotional and audience labels are hypotheses, not measured customer attributes.</small></section>}<div className="insight-cards">{[['HOOK',result?.hook],['VALUE PROPOSITION',result?.value_proposition],['AUDIENCE HYPOTHESIS',result?.target_audience],['EMOTIONAL ANGLE',result?.emotional_angle],['CTA INTERPRETATION · MODEL',result?.cta_assessment],['VISUAL READ',result?.visual_analysis]].map(([label,value])=><div className="insight-card" key={label}><span>{label}</span><p>{value||'Not established from available evidence.'}</p></div>)}</div><div className="xray-chart-grid"><EvidenceDonut items={evidenceSourceMix as EvidenceMixItem[]} total={evidenceSourceTotal}/><DimensionProfile dimensions={result?.dimensions||{}}/></div><div className="dimensions"><div className="section-subhead"><b>CREATIVE DIMENSIONS</b><span>0–5 ASSESSMENT</span></div>{Object.entries(result?.dimensions||{}).map(([key,val])=>{const group=/hook|value|audience|problem/i.test(key)?'Messaging':/emotion|appeal/i.test(key)?'Emotion':/offer|cta|conversion/i.test(key)?'Conversion path':'Execution';const tone=group==='Messaging'?'blue':group==='Emotion'?'violet':group==='Conversion path'?'amber':'lime';return <div className="dimension" key={key}><div><span>{titleCase(key)}</span><b>{val.score}/5</b></div><div className="bar"><i className={`dimension-${tone}`} style={{width:`${val.score*20}%`}}/></div><div className="dimension-meta"><span className={`dimension-category ${tone}`}>{group}</span><small>{val.rationale}</small></div></div>})}</div><ConversionPanel data={result?.conversion_intelligence}/>{analysis.analysis_basis.includes('video')&&<div className="video-breakdown"><div className="section-subhead"><b>VIDEO BREAKDOWN</b><span>{mediaMeta?.duration_seconds?`${mediaMeta.duration_seconds.toFixed(1)} SEC`:''}</span></div>{mediaMeta&&<p className="muted">Source media · {mediaMeta.width}×{mediaMeta.height} · {mediaMeta.frame_rate||'—'} fps · {mediaMeta.video_codec||'codec unknown'} · Audio {mediaMeta.has_audio?'present':'not detected'}</p>}{result?.video_analysis&&<div className="video-summary">{Object.entries(result.video_analysis).filter(([key])=>!['timeline','transcript'].includes(key)).map(([key,value])=><div key={key}><b>{titleCase(key)}</b><p>{Array.isArray(value)?value.join(' · '):String(value??'Not established')}</p></div>)}</div>}{hasMedia&&mediaMeta?.media_kind==='video'&&(frameObservations.length>0||Boolean(timeline?.length))&&<VideoStoryboard src={`${analysis?.media_asset_id != null && analysis ? api.mediaForAnalysis(ad.id, analysis.id) : api.media(ad.id)}?v=${analysis?.id||0}`} events={storyboardEvents} frameObservations={frameObservations} onJump={seconds=>{if(videoRef.current){videoRef.current.currentTime=seconds;void videoRef.current.play().catch(()=>undefined)}}} />}{timeline?.map((event,i)=><div className="timeline-event" key={i}><time>{event.start_seconds.toFixed(1)}s–{event.end_seconds.toFixed(1)}s</time><div><b>{titleCase(event.event_type)}</b><p>{event.visual_description||'No confident visual description.'}</p>{event.on_screen_text&&<small>ON-SCREEN TEXT · MODEL EXTRACTED · {event.on_screen_text}</small>}{event.spoken_content&&<small>SPOKEN CONTENT · MODEL TRANSCRIPT · {event.spoken_content}</small>}{event.strategic_role&&<small>ROLE · {event.strategic_role}</small>}{hasMedia&&mediaMeta?.media_kind==='video'&&<button className="timeline-jump" type="button" onClick={()=>{if(videoRef.current){videoRef.current.currentTime=event.start_seconds;void videoRef.current.play().catch(()=>undefined)}}}>Jump to scene <ArrowUpRight size={12}/></button>}</div></div>)}{transcript?.length? <div className="transcript"><b>MODEL-GENERATED TRANSCRIPT · UNVERIFIED — VERIFY BEFORE QUOTING</b>{transcript.map((seg,i)=><p key={i}><time>{seg.start_seconds.toFixed(1)}s</time> {seg.text}</p>)}</div>:null}</div>}<div className="evidence-map"><div className="section-subhead"><b><Layers3 size={14}/> EVIDENCE MAP</b><span>{evidenceItems.length} CLAIMS · {evidenceSourceTotal} SOURCE REFERENCES</span></div><div className="evidence-map-rail">{evidenceSourceMix.map(item=><i key={item.label} className={`evidence-segment ${item.tone}`} style={{width:`${evidenceSourceTotal?item.count/evidenceSourceTotal*100:0}%`}} title={`${item.label}: ${item.count}`}/>)}</div><div className="evidence-map-legend">{evidenceSourceMix.map(item=><span key={item.label}><i className={item.tone}/>{item.label}<b>{item.count}</b></span>)}</div><p>Each colour identifies where the claim came from. Model observations and transcriptions are not independent verification.</p></div><div className="evidence"><div className="section-subhead"><b><ShieldCheck size={14}/> EVIDENCE INSPECTOR</b><span>{evidenceItems.length} CLAIMS</span></div>{evidenceItems.map((ev,i)=>{const sourceLabel=(ev.source_refs?.length?ev.source_refs:[ev.source]).join(' + ').replaceAll('_',' ').toUpperCase();const sourceTone=evidenceHas(ev,'audio')||evidenceHas(ev,'transcript')?'audio':evidenceHas(ev,'visual')||evidenceHas(ev,'video')||evidenceHas(ev,'image')?'visual':evidenceHas(ev,'ad_copy')||evidenceHas(ev,'copy')?'copy':'other';const rawClassification=(ev.classification||'MODEL_HYPOTHESIS').toUpperCase();const classification=rawClassification.replaceAll('_',' ');const verification=(ev.verification||'').toLowerCase();const evidenceTone=rawClassification.includes('MODEL_OBSERVATION')||verification.includes('model_observation')?'observed':rawClassification.includes('ADVERTISER_CLAIM')?'claim':rawClassification.includes('MODEL_HYPOTHESIS')?'inferred':'source';return <div className="evidence-row" key={i}><div className={`evidence-status evidence-${evidenceTone}`}>{evidenceTone==='observed'?<Eye size={15}/>:evidenceTone==='inferred'?<Lightbulb size={15}/>:evidenceTone==='claim'?<FileText size={15}/>:<ShieldCheck size={15}/>}</div><div><p>{ev.claim}</p>{ev.quote&&<blockquote>“{ev.quote}”</blockquote>}{!!ev.source_quotes&&Object.entries(ev.source_quotes).filter(([modality,quote])=>quote&&modality!==(ev.source_refs?.[0]||ev.source)).map(([modality,quote])=><blockquote key={modality}>{modality.toUpperCase()} · “{quote}”</blockquote>)}<div className="evidence-class-tags"><span className={`source-tag ${sourceTone}`}>{sourceLabel}</span><span className="source-tag classification">{classification}</span><span className="source-tag verification">{ev.verification.replaceAll('_',' ')}</span><span className="source-tag confidence">{(ev.confidence||'low')} confidence</span></div>{(ev.start_seconds!==null&&ev.start_seconds!==undefined)&&<small className="evidence-time">{ev.start_seconds.toFixed(1)}s{ev.end_seconds!==null&&ev.end_seconds!==undefined?`–${ev.end_seconds.toFixed(1)}s`:''}</small>}{ev.frame_id&&<button className="evidence-frame-jump" type="button" onClick={()=>{const frame=frameObservations.find(item=>item.frame_id===ev.frame_id);if(frame&&videoRef.current){videoRef.current.currentTime=frame.timestamp_seconds;void videoRef.current.play().catch(()=>undefined)}}}>Open {ev.frame_id} <ArrowUpRight size={11}/></button>}{!!ev.limitations?.length&&<small className="evidence-limit">{ev.limitations.join(' · ')}</small>}</div></div>})}{!evidenceItems.length&&<p className="muted">No evidence items returned.</p>}</div>{!!result?.limitations?.length&&<div className="limitations"><b>LIMITATIONS</b>{result.limitations.map((x,i)=><p key={i}>— {x}</p>)}</div>}{job?.status==='completed'&&<div className="job-timing-summary"><div><span>LAST X-RAY DURATION</span><b>{job.duration_seconds===null?'—':`${job.duration_seconds.toFixed(1)}s`}</b></div><details><summary>Stage timing breakdown</summary><div className="job-timing-list">{Object.entries(job.stage_timings||{}).map(([stage,seconds])=><span key={stage}>{titleCase(stage)} <b>{seconds.toFixed(1)}s</b></span>)}</div></details></div>}<div className="provenance">ANALYSIS #{analysis.id} · {analysis.model_name} · {analysis.analysis_basis.replace(/_/g,' ').toUpperCase()} · {new Date(analysis.created_at).toLocaleString()}</div></>:<div className="analysis-empty"><div className="pulse-icon"><BrainCircuit size={23}/></div><h3>Ready to look beneath the surface.</h3><p>Run an analysis to extract the hook, audience hypothesis, emotional angle, value proposition, visual execution and evidence-backed creative assessment.</p><div className="requirements"><div><BadgeCheck size={15}/> Captured ad copy</div><div><BadgeCheck size={15}/> {hasMedia?(mediaMeta?.media_kind==='video'?'Original video attached':'Original image attached'):'Image or video optional, but needed for visual insights'}</div><div><BadgeCheck size={15}/> Gemini API key configured</div></div><button className="primary-btn wide" onClick={runAnalysis} disabled={demoMode||busy||(!ad.ad_text&&!ad.headline&&!ad.description&&!ad.call_to_action&&!hasMedia)}><Sparkles size={15}/> {demoMode?'Live X-Ray unavailable in demo':'Analyse this creative'} <ArrowUpRight size={15}/></button><small className="muted">{demoMode?'Sample record only. Demo mode does not call the AI provider or create analysis results.':'Results are generated from this ad and its attached source material only.'}</small></div>}</div></div></>}</section></div>}
   <footer className="footer"><span>ADPULSE <b>×</b> CREATIVE INTELLIGENCE</span><span>OBSERVE CLEARLY. DECIDE WITH EVIDENCE.</span><span className="release-version">v1.6.0 · EVIDENCE → REVIEW → EXPERIMENT → LEARNING</span><span><Command size={12}/> PRIVATE WORKSPACE</span></footer></div>
  </main>
 </div>
}



export default function App() {
  const [identity, setIdentity] = useState<UserIdentity | null>(null)
  const [checking, setChecking] = useState(true)
  const [authError, setAuthError] = useState('')
  const [demoMode, setDemoMode] = useState(false)
  const identityBeforeDemo = useRef<UserIdentity | null>(null)

  useEffect(() => {
    let active = true
    api.me().then(async value => {
      await api.csrf()
      if (active) setIdentity(value)
    }).catch(() => {
      if (active) setIdentity(null)
    }).finally(() => {
      if (active) setChecking(false)
    })
    return () => { active = false }
  }, [])

  async function authenticated() {
    setAuthError('')
    try {
      setIdentity(await api.me())
    } catch (cause) {
      setAuthError(cause instanceof Error ? cause.message : 'Could not verify the new session.')
      throw cause
    }
  }

  async function signOut() {
    if (demoMode) {
      setDemoMode(false)
      setIdentity(identityBeforeDemo.current)
      identityBeforeDemo.current = null
      return
    }
    try { await api.logout() } finally { setIdentity(null) }
  }

  async function switchToDemo() {
    // Demo navigation must never revoke the user's real server-side session.
    enterDemo()
  }

  function enterDemo() {
    if (!demoMode && identity && identity.id !== 0) {
      identityBeforeDemo.current = identity
    }
    setDemoMode(true)
    setIdentity({ id: 0, email: 'demo@adpulse.local', organization: { id: 0, name: 'Demo workspace' }, role: 'viewer', email_verified: false })
  }

  if (checking) return <div className="auth-loading">ADPULSE <span>SECURE SESSION CHECK</span></div>
  if (!identity) return <AuthScreen onAuthenticated={authenticated} onDemo={enterDemo} initialError={authError} />
  return <ProductApp key={demoMode ? 'demo' : `user-${identity.id}`} identity={identity} onSignOut={signOut} onSwitchToDemo={switchToDemo} demoMode={demoMode} />
}
