import { useEffect, useMemo, useState } from 'react'

type Kind = 'quality' | 'maintenance'
type InspectionView = 'bottom' | 'body' | 'cap'
type Run = {
  id: number; kind: Kind; created_at: string; input: Record<string, unknown>;
  result: { flagged: boolean; status: string; inspection_view?: InspectionView; confidence_threshold?: number; detections?: { label: string; confidence: number; box_xyxy: number[] }[]; image_width?: number; image_height?: number; model_score?: number; validation_threshold?: number; notice: string }
  review_status: 'pending' | 'reviewed'; image_url: string | null
}
type ProductionRecord = {
  id: number; production_date: string; line_name: string; shift_name: string; product_name: string;
  planned_minutes: number; downtime_minutes: number; downtime_reason: string; total_units: number;
  rejected_units: number; good_units: number; ideal_cycle_seconds: number;
  is_sample: boolean;
  availability_pct: number | null; performance_pct: number | null;
  quality_pct: number | null; oee_pct: number | null; created_at: string
}
type ProductionTotals = {
  planned_minutes: number; downtime_minutes: number; run_minutes: number;
  total_units: number; good_units: number; rejected_units: number;
  availability_pct: number | null; performance_pct: number | null;
  quality_pct: number | null; oee_pct: number | null
}
type ProductionAnalytics = {
  start_date: string; end_date: string; record_count: number;
  source: 'entered' | 'sample' | 'all'; data_source: string; totals: ProductionTotals;
  line_name: string | null; product_name: string | null;
  available_lines: string[]; available_products: string[];
  daily: ({ date: string } & ProductionTotals)[];
  by_line: ({ line_name: string; record_count: number } & ProductionTotals)[];
  by_product: ({ product_name: string; record_count: number } & ProductionTotals)[];
  downtime_reasons: { reason: string; minutes: number; records: number }[];
  highlights: string[]; recent_records: ProductionRecord[]; metric_notes: string[]
}
type AdvisorAssessment = { area: string; known: string; unknown: string; verify: string; ask: string }
type AdvisorRecommendation = { status: 'matched' | 'insufficient_data' | 'no_rule'; title: string; observation: string; evidence: string[]; limitation: string; next_action: string; owner: string; follow_up_kpi: string; record_refs: (number | null)[] }
type AdvisorData = { snapshot: { start_date: string; end_date: string; source: 'entered' | 'sample'; data_source: string; demo_data: boolean; max_recoverable_minutes: number; record_count: number; line_name: string | null; product_name: string | null; totals: ProductionTotals; recent_records: ProductionRecord[]; source_summary_url: string }; recommendation: AdvisorRecommendation; assessment: AdvisorAssessment[] }
type ROIScenarios = { assumptions: Record<string, number>; scenarios: { label: string; recovered_minutes_per_shift: number; gross_monthly_benefit: number; net_monthly_benefit: number; payback_months: number | null; simple_first_year_roi_pct: number | null }[]; note: string }
type Page = 'quality' | 'maintenance' | 'history' | 'analytics' | 'advisor'
const API = ''
const sensorFields = [
  { key: 'air_temperature_k', label: 'Air temperature', unit: 'K', hint: 'Kelvin' },
  { key: 'process_temperature_k', label: 'Process temperature', unit: 'K', hint: 'Kelvin' },
  { key: 'rotational_speed_rpm', label: 'Rotational speed', unit: 'rpm', hint: 'Revolutions per minute' },
  { key: 'torque_nm', label: 'Torque', unit: 'Nm', hint: 'Newton metres' },
  { key: 'tool_wear_min', label: 'Tool wear', unit: 'min', hint: 'Minutes' },
] as const

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API}${url}`, init)
  if (!response.ok) {
    const data = await response.json().catch(() => null)
    const message = typeof data?.detail === 'string' ? data.detail : `Request failed (${response.status})`
    throw new Error(message)
  }
  return response.json() as Promise<T>
}
function Icon({ name }: { name: string }) {
  const paths: Record<string, string> = { logo: 'M12 2 3 7v10l9 5 9-5V7l-9-5Zm0 4 5 3v6l-5 3-5-3V9l5-3Zm-2 5h4v2h-4z', quality: 'M4 4h16v16H4z M8 8h8v8H8z', maintenance: 'M12 3 3 20h18L12 3Zm0 5 5 9H7l5-9Zm-1 3v3h2v-3h-2Zm0 4v2h2v-2h-2Z', history: 'M3 12a9 9 0 1 0 2.64-6.36L3 3v6h6L6.08 6.08A7 7 0 1 1 5 12H3Zm8-5h2v5l4 2-1 1.73-5-2.73V7Z', analytics: 'M4 19h16M6 16v-5m6 5V5m6 11V9', arrow: 'M5 12h14m-7-7 7 7-7 7', upload: 'M12 16V4m-5 5 5-5 5 5M4 20h16', check: 'm5 12 4 4L19 6', wrench: 'M21 7a6 6 0 0 1-8 5.65L7 18.66A2.12 2.12 0 1 1 4 15.66l6-6A6 6 0 0 1 18 2l-3 3 3 3 3-3Z', clock: 'M12 8v4l3 2m6-2a9 9 0 1 1-18 0 9 9 0 0 1 18 0Z' }
  return <svg className="icon" viewBox="0 0 24 24" aria-hidden="true"><path d={paths[name] ?? paths.logo} /></svg>
}
function Badge({ flagged, kind }: { flagged: boolean; kind: Kind }) {
  const text = kind === 'quality' ? (flagged ? 'Possible defect' : 'No defect detected') : (flagged ? 'Flag for review' : 'Below demo threshold')
  return <span className={`badge ${flagged ? 'badge-warn' : 'badge-good'}`}><span className="badge-dot" />{text}</span>
}
function localDate(daysAgo = 0) {
  const date = new Date()
  date.setDate(date.getDate() - daysAgo)
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`
}
function percent(value: number | null) { return value == null ? '—' : `${Number(value.toFixed(2))}%` }
function App() {
  const [page, setPage] = useState<Page>('quality')
  const [runs, setRuns] = useState<Run[]>([])
  const [historyBusy, setHistoryBusy] = useState(false)
  const [historyError, setHistoryError] = useState('')
  const [apiOnline, setApiOnline] = useState(false)
  const [inspectionViews, setInspectionViews] = useState<InspectionView[]>(['bottom'])

  async function loadHistory() {
    setHistoryBusy(true); setHistoryError('')
    try { setRuns(await request<Run[]>('/api/runs')) } catch (e) { setHistoryError(e instanceof Error ? e.message : 'Could not load history') }
    finally { setHistoryBusy(false) }
  }
  useEffect(() => {
    request<{ status: string; inspection_views?: InspectionView[] }>('/health').then(health => { setApiOnline(true); setInspectionViews(health.inspection_views?.length ? health.inspection_views : ['bottom']) }).catch(() => setApiOnline(false))
    void loadHistory()
  }, [])
  const pending = useMemo(() => runs.filter(r => r.review_status === 'pending').length, [runs])
  async function refreshHistory() { await loadHistory() }

  return <div className="shell">
    <aside className="sidebar">
      <div className="brand"><div className="brand-mark"><Icon name="logo" /></div><div><strong>Industrial<span>AI</span></strong><small>FACTORY INTELLIGENCE</small></div></div>
      <div className="workspace-label">WORKSPACE</div>
      <nav className="nav" aria-label="Main navigation">
        <button className={page === 'quality' ? 'nav-item active' : 'nav-item'} onClick={() => setPage('quality')}><Icon name="quality"/><span>Quality inspection</span></button>
        <button className={page === 'maintenance' ? 'nav-item active' : 'nav-item'} onClick={() => setPage('maintenance')}><Icon name="maintenance"/><span>Predictive maintenance</span></button>
        <button className={page === 'history' ? 'nav-item active' : 'nav-item'} onClick={() => { setPage('history'); void refreshHistory() }}><Icon name="history"/><span>Review history</span>{pending > 0 && <b className="nav-count">{pending}</b>}</button>
        <button className={page === 'analytics' ? 'nav-item active' : 'nav-item'} onClick={() => setPage('analytics')}><Icon name="analytics"/><span>Business intelligence</span></button>
        <button className={page === 'advisor' ? 'nav-item active' : 'nav-item'} onClick={() => setPage('advisor')}><Icon name="wrench"/><span>Digital advisor</span></button>
      </nav>
      <div className="sidebar-bottom"><div className="model-chip"><span className="pulse-dot"/> <div><b>Local models</b><small>Stage 2 + Stage 3</small></div><span className="online-dot" /></div><p>AI decisions support human review. They do not confirm defects or machine failures.</p></div>
    </aside>
    <main className="main">
      <header className="topbar"><div><div className="crumb">INDUSTRIALAI <span>/</span> {page === 'quality' ? 'QUALITY INSPECTION' : page === 'maintenance' ? 'PREDICTIVE MAINTENANCE' : page === 'history' ? 'REVIEW HISTORY' : page === 'advisor' ? 'DIGITAL CONSULTING' : 'BUSINESS INTELLIGENCE'}</div><h1>{page === 'quality' ? 'Quality inspection' : page === 'maintenance' ? 'Predictive maintenance' : page === 'history' ? 'Review history' : page === 'advisor' ? 'Digital advisor' : 'Business intelligence'}</h1></div><div className="topbar-right"><span className={`api-state ${apiOnline ? '' : 'offline'}`}><i />{apiOnline ? 'API connected' : 'API unavailable'}</span><div className="avatar">SC</div></div></header>
      <div className="content">
        {page === 'quality' && <QualityScreen inspectionViews={inspectionViews} onRun={async () => { await refreshHistory() }} />}
        {page === 'maintenance' && <MaintenanceScreen onRun={async () => { await refreshHistory() }} />}
        {page === 'history' && <HistoryScreen runs={runs} loading={historyBusy} error={historyError} onRefresh={refreshHistory} onReview={async id => { await request<Run>(`/api/runs/${id}/review`, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ review_status: 'reviewed' }) }); await refreshHistory() }} />}
        {page === 'analytics' && <AnalyticsScreen />}
        {page === 'advisor' && <AdvisorScreen />}
      </div>
      <footer className="footer"><span>INDUSTRIALAI · {page === 'analytics' ? 'STAGE 5' : page === 'advisor' ? 'STAGE 6' : 'STAGE 4'}</span><span>Recommendations support human review; no automatic machine changes</span></footer>
    </main>
  </div>
}
function QualityScreen({ onRun, inspectionViews }: { onRun: (r: Run) => Promise<void>; inspectionViews: InspectionView[] }) {
  const [file, setFile] = useState<File | null>(null), [preview, setPreview] = useState(''), [busy, setBusy] = useState(false), [error, setError] = useState(''), [run, setRun] = useState<Run | null>(null)
  const [view, setView] = useState<InspectionView>('bottom')
  useEffect(() => { if (!file) { setPreview(''); return } const url = URL.createObjectURL(file); setPreview(url); return () => URL.revokeObjectURL(url) }, [file])
  async function submit(e: React.FormEvent) {
    e.preventDefault(); setError(''); setRun(null)
    if (!inspectionViews.includes(view)) { setError(`Bottle-${view} model is not available. The project does not run an untrained model.`); return }
    if (!file) { setError('Choose a bottle image first.'); return }
    if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type)) { setError('Use a JPG, PNG, or WebP image.'); return }
    if (file.size > 12 * 1024 * 1024) { setError('Image must be 12 MB or smaller.'); return }
    setBusy(true)
    try { const body = new FormData(); body.append('file', file); const result = await request<Run>(`/api/quality/predict?view=${view}`, { method: 'POST', body }); setRun(result); await onRun(result) }
    catch (e) { setError(e instanceof Error ? e.message : 'Prediction failed. Check that the backend is running.') }
    finally { setBusy(false) }
  }
  const dims = run?.result.image_width && run.result.image_height ? { width: Math.min(560, 520 * run.result.image_width / run.result.image_height), aspectRatio: `${run.result.image_width} / ${run.result.image_height}` } : undefined
  return <div className="screen-grid">
    <section className="card form-card"><div className="section-head"><div><span className="eyebrow">VISION MODEL · YOLO</span><h2>Inspect a bottle</h2><p>Choose the view that matches your photo.</p></div><div className="round-icon purple"><Icon name="quality"/></div></div>
      <form onSubmit={submit}>
        <label className="field-label" htmlFor="inspection-view">Inspection view <span>Only use the matching camera angle</span></label>
        <select id="inspection-view" value={view} onChange={e => { setView(e.target.value as InspectionView); setRun(null); setError('') }}>
          <option value="bottom">Bottle bottom · v1 model</option>
          <option value="body" disabled={!inspectionViews.includes('body')}>Bottle body · {inspectionViews.includes('body') ? 'model available' : 'training and evaluation required'}</option>
          <option value="cap" disabled={!inspectionViews.includes('cap')}>Bottle cap · condition / plastic vs metal · {inspectionViews.includes('cap') ? 'model available' : 'training and evaluation required'}</option>
        </select>
        <div className="threshold-note"><span className="note-icon">i</span><p>{view === 'bottom' ? <>The installed model was trained on bottle-bottom images. It does not inspect the cap or side body.</> : view === 'body' ? <>Body inspection needs its own trained model and held-out evaluation. Matching the camera view and bottle type matters.</> : <>Cap defect and plastic-versus-metal checks need close-up labeled cap images and a separate evaluated model. They are not available in the current app yet.</>}</p></div>
        <label className="upload-zone" htmlFor="bottle-file"><div className="upload-icon"><Icon name="upload"/></div><b>Choose an image to inspect</b><span>JPG, PNG or WebP · Up to 12 MB</span><input id="bottle-file" type="file" accept="image/jpeg,image/png,image/webp" onChange={e => { setFile(e.target.files?.[0] ?? null); setRun(null); setError('') }} /><strong className="file-button">Browse files</strong>{file && <small className="selected-file">{file.name} · {(file.size / 1024).toFixed(0)} KB</small>}</label>
        {error && <div role="alert" className="message error">{error}</div>}
        <button className="primary-button full" type="submit" disabled={busy || !inspectionViews.includes(view)}>{busy ? <><span className="spinner"/> Inspecting image…</> : <>Run inspection <Icon name="arrow"/></>}</button>
      </form>
      <div className="threshold-note"><span className="note-icon">i</span><p>{view === 'bottom' && <>Using the saved Stage 2 model and its validation threshold <b>0.1583</b>. Results are suggestions for a human inspector.</>}{view !== 'bottom' && (inspectionViews.includes(view) ? <>Using a separate, evaluated {view} model. Results still require human review.</> : <>This {view} model is not installed yet. Add view-specific training images, train it, and evaluate it before enabling this option.</>)}</p></div>
    </section>
    <section className="card result-card"><div className="section-head"><div><span className="eyebrow">INSPECTION RESULT</span><h2>Image analysis</h2></div>{run && <Badge flagged={run.result.flagged} kind="quality"/>}</div>
      {!run ? <div className="empty-result"><div className="empty-illustration"><div className="bottle-shape"><i/><i/></div><span className="scan-line"/></div><b>Results will appear here</b><p>Upload a bottle photo to see the model output and any detected regions.</p></div> : <div className="result-body">
        <div className="image-frame" style={dims}><img src={preview} alt="Bottle submitted for quality inspection" />{run.result.image_width && run.result.image_height && <svg className="detection-layer" viewBox={`0 0 ${run.result.image_width} ${run.result.image_height}`} preserveAspectRatio="none">{run.result.detections?.map((d, i) => <g key={i}><rect x={d.box_xyxy[0]} y={d.box_xyxy[1]} width={d.box_xyxy[2]-d.box_xyxy[0]} height={d.box_xyxy[3]-d.box_xyxy[1]} fill="rgba(237,112,72,.14)" stroke="#ed7048" strokeWidth={Math.max(run.result.image_width! / 330, 2)} /><rect x={d.box_xyxy[0]} y={Math.max(0,d.box_xyxy[1]-30)} width="180" height="30" fill="#ed7048"/><text x={d.box_xyxy[0]+8} y={Math.max(20,d.box_xyxy[1]-9)} fill="white" fontSize="21" fontWeight="600">{d.label} {(d.confidence*100).toFixed(1)}%</text></g>)}</svg>}</div>
        <div className="result-details"><div><span className="eyebrow">MODEL OUTPUT</span><h3>{run.result.flagged ? 'Possible defect detected' : 'No defect detected'}</h3><p>{run.result.notice}</p></div><div className="detection-list">{run.result.detections?.length ? run.result.detections.map((d,i)=><div className="detection-row" key={i}><span><i className="detection-dot"/>{d.label} · region {i+1}</span><b>{(d.confidence*100).toFixed(1)}% confidence</b></div>) : <div className="detection-row"><span><i className="detection-dot clear"/>No regions above threshold</span><b>Threshold {(run.result.confidence_threshold! * 100).toFixed(1)}%</b></div>}</div><div className="saved-tag"><Icon name="check"/> Saved to review history · Run #{run.id}</div></div>
      </div>}
    </section>
  </div>
}
function MaintenanceScreen({ onRun }: { onRun: (r: Run) => Promise<void> }) {
  const [values,setValues] = useState<Record<string,string>>({ air_temperature_k:'', process_temperature_k:'', rotational_speed_rpm:'', torque_nm:'', tool_wear_min:'' }), [machineType,setMachineType] = useState('L'), [busy,setBusy] = useState(false), [error,setError] = useState(''), [run,setRun] = useState<Run|null>(null)
  async function submit(e: React.FormEvent) {
    e.preventDefault(); setError(''); setRun(null)
    const missing = sensorFields.filter(f => values[f.key].trim() === '')
    if (missing.length) { setError(`Enter a value for ${missing.map(f=>f.label.toLowerCase()).join(', ')}.`); return }
    const nums = sensorFields.map(f => Number(values[f.key]))
    if (nums.some(n => !Number.isFinite(n) || n < 0)) { setError('Enter a valid, non-negative number for every sensor reading.'); return }
    setBusy(true)
    try { const result = await request<Run>('/api/maintenance/predict', { method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({ machine_type:machineType, ...Object.fromEntries(sensorFields.map((f,i)=>[f.key,nums[i]])) }) }); setRun(result); await onRun(result) }
    catch(e) { setError(e instanceof Error ? e.message : 'Prediction failed. Check that the backend is running.') }
    finally { setBusy(false) }
  }
  return <div className="screen-grid maintenance-grid">
    <section className="card form-card"><div className="section-head"><div><span className="eyebrow">AI4I 2020 · RANDOM FOREST</span><h2>Check machine readings</h2><p>Enter the latest sensor values to screen for a possible failure signal.</p></div><div className="round-icon amber"><Icon name="maintenance"/></div></div>
      <form onSubmit={submit} noValidate><label className="field-label" htmlFor="machine-type">Product type <span>AI4I class</span></label><select id="machine-type" value={machineType} onChange={e=>setMachineType(e.target.value)}><option value="L">L · Low</option><option value="M">M · Medium</option><option value="H">H · High</option></select>
        <div className="sensor-fields">{sensorFields.map(f=><label className="sensor-field" key={f.key}><span>{f.label}<small>{f.hint}</small></span><div><input type="number" min="0" step="any" value={values[f.key]} onChange={e=>setValues(v=>({...v,[f.key]:e.target.value}))} aria-label={`${f.label} in ${f.unit}`} placeholder="0.0"/><b>{f.unit}</b></div></label>)}</div>
        {error&&<div role="alert" className="message error">{error}</div>}
        <button className="primary-button full" disabled={busy}>{busy?<><span className="spinner"/> Scoring readings…</> : <>Check failure signal <Icon name="arrow"/></>}</button>
      </form><div className="threshold-note"><span className="note-icon">i</span><p>Threshold <b>0.4285</b>, selected using validation data. The AI4I data is synthetic; this score is not a real-world failure probability.</p></div>
    </section>
    <section className="card result-card"><div className="section-head"><div><span className="eyebrow">MAINTENANCE SCREEN</span><h2>Failure signal</h2></div>{run&&<Badge flagged={run.result.flagged} kind="maintenance"/>}</div>
      {!run?<div className="empty-result"><div className="sensor-art"><div className="dial"><span>AI</span><i/></div><div className="signal-bars"><i/><i/><i/><i/><i/><i/></div><div className="art-rule"/></div><b>Awaiting sensor readings</b><p>Fill all fields to see the model score and review recommendation.</p></div>:<div className="result-details maintenance-result"><div className="score-display"><span className="eyebrow">MODEL SCORE</span><div className={`score-number ${run.result.flagged?'score-warn':''}`}>{(run.result.model_score!*100).toFixed(1)}<small>%</small></div><div className="score-track"><i style={{width:`${Math.min(100,run.result.model_score!*100)}%`}}/></div><div className="score-scale"><span>0%</span><span>Review threshold {(run.result.validation_threshold!*100).toFixed(1)}%</span><span>100%</span></div></div><div className="result-callout"><div className="round-icon small amber"><Icon name={run.result.flagged?'wrench':'check'}/></div><div><b>{run.result.flagged?'Send for human review':'Below the demo threshold'}</b><p>{run.result.notice}</p></div></div><div className="saved-tag"><Icon name="check"/> Saved to review history · Run #{run.id}</div></div>}
    </section>
  </div>
}
function AnalyticsScreen() {
  const [startDate, setStartDate] = useState(localDate(29)), [endDate, setEndDate] = useState(localDate())
  const [source, setSource] = useState<'entered' | 'sample' | 'all'>('entered')
  const [lineName, setLineName] = useState(''), [productName, setProductName] = useState('')
  const [data, setData] = useState<ProductionAnalytics | null>(null), [loading, setLoading] = useState(false), [error, setError] = useState('')
  const [saveError, setSaveError] = useState(''), [saving, setSaving] = useState(false), [sampleBusy, setSampleBusy] = useState(false), [sampleMessage, setSampleMessage] = useState(''), [refreshKey, setRefreshKey] = useState(0)
  const [form, setForm] = useState({ production_date: localDate(), line_name: '', shift_name: '', product_name: '', planned_minutes: '480', downtime_minutes: '0', downtime_reason: 'No downtime', total_units: '', good_units: '', ideal_cycle_seconds: '' })
  useEffect(() => {
    let active = true
    setLoading(true); setError(''); setData(null)
    const query = new URLSearchParams()
    if (startDate) query.set('start', startDate)
    if (endDate) query.set('end', endDate)
    query.set('source', source)
    if (lineName) query.set('line_name', lineName)
    if (productName) query.set('product_name', productName)
    request<ProductionAnalytics>(`/api/analytics/production?${query}`)
      .then(result => { if (active) { setData(result); if (lineName && !result.available_lines.includes(lineName)) setLineName(''); if (productName && !result.available_products.includes(productName)) setProductName('') } })
      .catch(e => { if (active) setError(e instanceof Error ? e.message : 'Could not load production analytics') })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [startDate, endDate, source, lineName, productName, refreshKey])
  async function submit(e: React.FormEvent) {
    e.preventDefault(); setSaveError('')
    const numeric = ['planned_minutes', 'downtime_minutes', 'total_units', 'good_units', 'ideal_cycle_seconds'] as const
    if (!form.production_date || !form.line_name.trim() || !form.shift_name.trim() || !form.product_name.trim() || numeric.some(key => form[key].trim() === '' || !Number.isFinite(Number(form[key])))) {
      setSaveError('Complete every field with a valid number.'); return
    }
    if (Number(form.good_units) > Number(form.total_units)) { setSaveError('Good units cannot exceed total units.'); return }
    setSaving(true)
    try {
      const saved = await request<ProductionRecord>('/api/production/records', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ production_date: form.production_date, line_name: form.line_name, shift_name: form.shift_name, product_name: form.product_name, planned_minutes: Number(form.planned_minutes), downtime_minutes: Number(form.downtime_minutes), downtime_reason: form.downtime_reason, total_units: Number(form.total_units), rejected_units: Number(form.total_units) - Number(form.good_units), ideal_cycle_seconds: Number(form.ideal_cycle_seconds) }) })
      setStartDate(saved.production_date); setEndDate(saved.production_date); setSource('entered')
      setForm(current => ({ ...current, total_units: '', good_units: '', downtime_minutes: '' }))
      setRefreshKey(key => key + 1)
    } catch (e) { setSaveError(e instanceof Error ? e.message : 'Could not save this shift record') }
    finally { setSaving(false) }
  }
  async function loadSampleData() {
    setSampleBusy(true); setSampleMessage(''); setError('')
    try {
      const result = await request<{ loaded: number; already_loaded: boolean; start_date: string; end_date: string }>('/api/production/sample-data', { method: 'POST' })
      setStartDate(result.start_date); setEndDate(result.end_date); setSource('sample')
      setSampleMessage(result.already_loaded ? 'Sample dataset was already loaded; showing its records.' : `Loaded ${result.loaded} clearly labeled synthetic shift records.`)
    } catch (e) { setError(e instanceof Error ? e.message : 'Could not load sample shift data') }
    finally { setSampleBusy(false) }
  }
  const totals = data?.totals
  const daily = data?.daily.slice(-14) ?? []
  const maxUnits = Math.max(1, ...daily.map(day => day.total_units))
  const maxDowntime = Math.max(1, ...daily.map(day => day.downtime_minutes))
  const maxReasonMinutes = Math.max(1, ...(data?.downtime_reasons.map(item => item.minutes) ?? []))
  const exportQuery = new URLSearchParams({ source })
  if (startDate) exportQuery.set('start', startDate)
  if (endDate) exportQuery.set('end', endDate)
  if (lineName) exportQuery.set('line_name', lineName)
  if (productName) exportQuery.set('product_name', productName)
  return <div className="analytics-page">
    <div className="analytics-intro"><div><span className="eyebrow">STAGE 5 · PRODUCTION ANALYTICS</span><p>Log shift results and review production, downtime, quality, and OEE for the selected period.</p></div><div className="manual-source">{source === 'sample' ? 'Synthetic sample' : source === 'all' ? 'Combined sources' : 'Manual entries'}</div></div>
    <div className="analytics-range card"><div><b>Reporting period</b><span>{data?.data_source ?? 'Metrics are calculated from saved shift entries.'}</span></div><label>From<input type="date" value={startDate} max={endDate} onChange={e => setStartDate(e.target.value)} /></label><label>To<input type="date" value={endDate} min={startDate} onChange={e => setEndDate(e.target.value)} /></label><label>Data source<select value={source} onChange={e => { setSource(e.target.value as 'entered' | 'sample' | 'all'); setSampleMessage('') }}><option value="entered">Manual entries</option><option value="sample">Synthetic sample</option><option value="all">Combined</option></select></label><label>Line<select value={lineName} onChange={e => setLineName(e.target.value)}><option value="">All lines</option>{(data?.available_lines ?? []).map(line => <option key={line} value={line}>{line}</option>)}</select></label><label>Product / SKU<select value={productName} onChange={e => setProductName(e.target.value)}><option value="">All products</option>{(data?.available_products ?? []).map(product => <option key={product} value={product}>{product}</option>)}</select></label><a key={exportQuery.toString()} className="secondary-button" href={`/api/analytics/production/export.csv?${exportQuery}`} download>Export CSV</a><button className="secondary-button" onClick={() => setRefreshKey(key => key + 1)} disabled={loading}>Refresh</button></div>
    {error && <div role="alert" className="message error">{error}</div>}
    {sampleMessage && <div className="message sample-message">{sampleMessage} This dataset is invented for demonstration and does not describe real production.</div>}
    {source === 'sample' && <div className="sample-notice"><b>Synthetic demo data</b><span>These illustrative bottle/packaging shift records are not real factory results. Keep this source selected to view the bundled sample separately from your manual entries.</span></div>}
    {source === 'all' && <div className="message analytics-warning">Combined view includes synthetic demo rows and manual shift entries. Use it for UI demonstration only, not operational reporting.</div>}
    {loading && !data ? <div className="card table-state"><span className="spinner"/>Loading production analytics…</div> : <>
      <div className="kpi-grid">
        <article className="card kpi-card"><span>Overall equipment effectiveness</span><b>{percent(totals?.oee_pct ?? null)}</b><small>OEE for selected records</small></article>
        <article className="card kpi-card"><span>Total units</span><b>{(totals?.total_units ?? 0).toLocaleString()}</b><small>{(totals?.good_units ?? 0).toLocaleString()} good units</small></article>
        <article className="card kpi-card"><span>Rejected units</span><b>{(totals?.rejected_units ?? 0).toLocaleString()}</b><small>{percent(totals && totals.total_units ? (totals.rejected_units / totals.total_units) * 100 : null)} of recorded output</small></article>
        <article className="card kpi-card"><span>Downtime</span><b>{((totals?.downtime_minutes ?? 0) / 60).toFixed(1)}<small> h</small></b><small>Across {((totals?.planned_minutes ?? 0) / 60).toFixed(1)} planned hours</small></article>
      </div>
      <div className="oee-grid">
        <article className="card oee-card"><span className="eyebrow">AVAILABILITY</span><b>{percent(totals?.availability_pct ?? null)}</b><small>{(totals?.run_minutes ?? 0).toFixed(0)} min run time ÷ {(totals?.planned_minutes ?? 0).toFixed(0)} min planned</small></article>
        <article className="card oee-card"><span className="eyebrow">PERFORMANCE</span><b>{percent(totals?.performance_pct ?? null)}</b><small>Ideal cycle output ÷ run time</small></article>
        <article className="card oee-card"><span className="eyebrow">QUALITY</span><b>{percent(totals?.quality_pct ?? null)}</b><small>Good units ÷ total units</small></article>
        <article className="card oee-card"><span className="eyebrow">SOURCE RECORDS</span><b>{data?.record_count ?? 0}</b><small>Shift entries in this period</small></article>
      </div>
      {totals && (totals.performance_pct ?? 0) > 100 && <div className="message analytics-warning">Performance exceeds 100%. Check the ideal cycle time and shift entries; OEE may also exceed 100% until the source data is corrected.</div>}
      <div className="analytics-charts">
        <section className="card analytics-chart"><div className="section-head"><div><span className="eyebrow">OUTPUT TREND</span><h2>Daily production</h2><p>Last 14 recorded days in the selected period.</p></div></div>{daily.length ? <div className="bar-list">{daily.map(day=><div className="bar-row" key={day.date}><time>{day.date.slice(5)}</time><div className="bar-track"><i style={{ width: `${Math.max(1, day.total_units / maxUnits * 100)}%` }} /></div><b>{day.total_units.toLocaleString()}</b></div>)}</div> : <div className="analytics-empty">No shift records in this period.</div>}</section>
        <section className="card analytics-chart"><div className="section-head"><div><span className="eyebrow">DOWNTIME TREND</span><h2>Lost production time</h2><p>Recorded downtime minutes by production date.</p></div></div>{daily.length ? <div className="bar-list downtime-bars">{daily.map(day=><div className="bar-row" key={day.date}><time>{day.date.slice(5)}</time><div className="bar-track"><i style={{ width: `${day.downtime_minutes ? Math.max(1, day.downtime_minutes / maxDowntime * 100) : 0}%` }} /></div><b>{day.downtime_minutes.toFixed(0)} min</b></div>)}</div> : <div className="analytics-empty">No shift records in this period.</div>}</section>
      </div>
      <div className="analytics-charts analytics-breakdowns">
        <section className="card analytics-chart"><div className="section-head"><div><span className="eyebrow">DOWNTIME CAUSES</span><h2>Recorded reasons</h2><p>Reason totals are manually entered with each shift.</p></div></div>{data?.downtime_reasons.length ? <div className="bar-list downtime-bars">{data.downtime_reasons.map(item=><div className="bar-row reason-row" key={item.reason}><span>{item.reason}</span><div className="bar-track"><i style={{ width: `${item.minutes / maxReasonMinutes * 100}%` }} /></div><b>{item.minutes.toFixed(0)} min</b></div>)}</div> : <div className="analytics-empty">No downtime reasons recorded.</div>}</section>
        <section className="card analytics-chart"><div className="section-head"><div><span className="eyebrow">AUTOMATIC HIGHLIGHTS</span><h2>What stands out</h2><p>Descriptive summaries of the selected records.</p></div></div><ul className="insight-list">{(data?.highlights ?? []).map((item, index)=><li key={index}>{item}</li>)}</ul></section>
      </div>
      <section className="card analytics-chart comparison-card"><div className="section-head"><div><span className="eyebrow">LINE / PRODUCT COMPARISON</span><h2>Shift performance by line</h2><p>Use like-for-like shifts and products when interpreting comparisons.</p></div></div>{data?.by_line.length ? <div className="shift-table-wrap"><table className="shift-table"><thead><tr><th>Line</th><th>Shifts</th><th>Units</th><th>Rejects</th><th>Downtime</th><th>Availability</th><th>Performance</th><th>Quality</th><th>OEE</th></tr></thead><tbody>{data.by_line.map(line=><tr key={line.line_name}><td>{line.line_name}</td><td>{line.record_count}</td><td>{line.total_units.toLocaleString()}</td><td>{line.rejected_units.toLocaleString()}</td><td>{line.downtime_minutes.toFixed(0)} min</td><td>{percent(line.availability_pct)}</td><td>{percent(line.performance_pct)}</td><td>{percent(line.quality_pct)}</td><td>{percent(line.oee_pct)}</td></tr>)}</tbody></table><table className="shift-table product-comparison"><thead><tr><th>Product / SKU</th><th>Shifts</th><th>Units</th><th>Rejects</th><th>OEE</th></tr></thead><tbody>{data.by_product.map(product=><tr key={product.product_name}><td>{product.product_name}</td><td>{product.record_count}</td><td>{product.total_units.toLocaleString()}</td><td>{product.rejected_units.toLocaleString()}</td><td>{percent(product.oee_pct)}</td></tr>)}</tbody></table></div> : <div className="analytics-empty">No records to compare yet.</div>}</section>
      <div className="analytics-lower">
        <section className="card shift-form-card"><div className="section-head"><div><span className="eyebrow">PRODUCTION INPUT</span><h2>Record a completed shift</h2><p>Use actual shift totals and the machine’s ideal cycle time.</p></div></div>
          <div className="sample-loader"><div><b>Try the dashboard with sample data</b><span>Loads 84 synthetic example shifts, marked separately from manual records.</span></div><button className="secondary-button" type="button" onClick={() => void loadSampleData()} disabled={sampleBusy}>{sampleBusy ? 'Loading…' : 'Load sample data'}</button></div>
          <form className="shift-form" onSubmit={submit}>
            <label>Production date<input type="date" required value={form.production_date} onChange={e => setForm(v => ({ ...v, production_date: e.target.value }))} /></label>
            <label>Line or machine<input required maxLength={80} placeholder="e.g. Line 1" value={form.line_name} onChange={e => setForm(v => ({ ...v, line_name: e.target.value }))} /></label>
            <label>Shift<input required maxLength={40} placeholder="e.g. Day" value={form.shift_name} onChange={e => setForm(v => ({ ...v, shift_name: e.target.value }))} /></label>
            <label>Product / SKU<input required maxLength={80} placeholder="e.g. 500 mL PET bottle" value={form.product_name} onChange={e => setForm(v => ({ ...v, product_name: e.target.value }))} /></label>
            <label>Planned production time <small>minutes, excluding planned breaks</small><input type="number" required min="1" max="1440" step="any" value={form.planned_minutes} onChange={e => setForm(v => ({ ...v, planned_minutes: e.target.value }))} /></label>
            <label>Unplanned downtime <small>minutes within planned time</small><input type="number" required min="0" max="1440" step="any" value={form.downtime_minutes} onChange={e => setForm(v => ({ ...v, downtime_minutes: e.target.value, downtime_reason: Number(e.target.value) === 0 ? 'No downtime' : v.downtime_reason === 'No downtime' ? 'Other' : v.downtime_reason }))} /></label>
            <label>Downtime reason<select required value={form.downtime_reason} onChange={e => setForm(v => ({ ...v, downtime_reason: e.target.value }))}><option>No downtime</option><option>Equipment fault</option><option>Changeover</option><option>Material shortage</option><option>Quality hold</option><option>Minor stoppage</option><option>Other</option></select></label>
            <label>Total units<input type="number" required min="0" step="1" value={form.total_units} onChange={e => setForm(v => ({ ...v, total_units: e.target.value }))} /></label>
            <label>Good units<input type="number" required min="0" step="1" value={form.good_units} onChange={e => setForm(v => ({ ...v, good_units: e.target.value }))} /></label>
            <label>Ideal cycle time <small>seconds per unit</small><input type="number" required min="0.0001" step="any" value={form.ideal_cycle_seconds} onChange={e => setForm(v => ({ ...v, ideal_cycle_seconds: e.target.value }))} /></label>
            {saveError && <div role="alert" className="message error form-span">{saveError}</div>}
            <button className="primary-button full form-span" type="submit" disabled={saving}>{saving ? <><span className="spinner"/> Saving shift…</> : 'Save shift record'}</button>
          </form>
          <div className="threshold-note"><span className="note-icon">i</span><p>OEE = availability × performance × quality. Planned time excludes planned breaks; downtime is unplanned stoppage. Performance above 100% is shown as entered and should prompt a data check. Shift records are manually entered; no machine or ERP integration is connected.</p></div>
        </section>
        <section className="card recent-shifts"><div className="section-head"><div><span className="eyebrow">SHIFT LOG</span><h2>Recent production records</h2><p>Records within the selected reporting period.</p></div></div>
          {data?.recent_records.length ? <div className="shift-table-wrap"><table className="shift-table"><thead><tr><th>Date / shift</th><th>Line</th><th>Units</th><th>Rejects</th><th>Downtime</th><th>OEE</th></tr></thead><tbody>{data.recent_records.map(record=><tr key={record.id}><td>{record.production_date}<small>{record.shift_name}</small></td><td>{record.line_name}{record.is_sample&&<small>Sample</small>}</td><td>{record.total_units.toLocaleString()}</td><td>{record.rejected_units.toLocaleString()}</td><td>{record.downtime_minutes.toFixed(0)} min</td><td>{percent(record.oee_pct)}</td></tr>)}</tbody></table></div> : <div className="analytics-empty">No shift records in this source and period.</div>}
        </section>
      </div>
    </>}
  </div>
}
function AdvisorScreen() {
  const [startDate, setStartDate] = useState(localDate())
  const [endDate, setEndDate] = useState(localDate())
  const [source, setSource] = useState<'entered' | 'sample'>('entered')
  const [lineName, setLineName] = useState('Test Bottle Line')
  const [productName, setProductName] = useState('500 mL PET Bottle')
  const [data, setData] = useState<AdvisorData | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [roi, setRoi] = useState({ recovered_minutes_per_shift: '5', comparable_shifts_per_month: '40', value_per_recovered_hour: '120', one_time_cost: '1000', monthly_running_cost: '50' })
  const [roiResult, setRoiResult] = useState<ROIScenarios | null>(null)
  const [roiBusy, setRoiBusy] = useState(false)
  const [roiError, setRoiError] = useState('')

  useEffect(() => {
    let active = true
    setLoading(true); setError(''); setData(null); setRoiResult(null); setRoiError('')
    const query = new URLSearchParams({ source })
    if (startDate) query.set('start', startDate)
    if (endDate) query.set('end', endDate)
    if (lineName.trim()) query.set('line_name', lineName.trim())
    if (productName.trim()) query.set('product_name', productName.trim())
    request<AdvisorData>(`/api/advisor/assessment?${query}`)
      .then(result => { if (active) setData(result) })
      .catch(e => { if (active) setError(e instanceof Error ? e.message : 'Could not load Stage 5 evidence') })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [startDate, endDate, source, lineName, productName])

  const recoverable = data?.snapshot.max_recoverable_minutes ?? 0
  const roiValues = Object.values(roi).map(value => value.trim() === '' ? NaN : Number(value))
  const roiValid = roiValues.every(Number.isFinite) && roiValues[0] > 0 && roiValues[1] > 0 && roiValues[2] >= 0 && roiValues[3] >= 0 && roiValues[4] >= 0 && roiValues[0] <= recoverable

  async function calculateScenarios() {
    setRoiError(''); setRoiResult(null)
    if (!roiValid || !data || recoverable <= 0) {
      setRoiError(recoverable <= 0 ? 'This evidence has no recorded Equipment fault minutes to bound a savings scenario.' : `Enter valid assumptions. Recovered minutes must be greater than zero and at most ${recoverable} minutes per shift.`)
      return
    }
    setRoiBusy(true)
    try {
      const result = await request<ROIScenarios>('/api/advisor/roi', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ start: startDate, end: endDate, source, line_name: lineName.trim() || null, product_name: productName.trim() || null, recovered_minutes_per_shift: roiValues[0], comparable_shifts_per_month: roiValues[1], value_per_recovered_hour: roiValues[2], one_time_cost: roiValues[3], monthly_running_cost: roiValues[4] }) })
      setRoiResult(result)
    } catch (e) { setRoiError(e instanceof Error ? e.message : 'Could not calculate ROI') }
    finally { setRoiBusy(false) }
  }

  const rec = data?.recommendation
  const totals = data?.snapshot.totals
  const query = new URLSearchParams({ source, start: startDate, end: endDate })
  if (lineName.trim()) query.set('line_name', lineName.trim())
  if (productName.trim()) query.set('product_name', productName.trim())
  const exportUrl = `/api/analytics/production/export.csv?${query}`
  return <div className="advisor-page">
    <div className="advisor-intro"><div><span className="eyebrow">STAGE 6 · DIGITAL CONSULTING</span><p>Trace a Stage 5 shift to a checkable next step, estimated scenarios, and a pilot plan.</p></div><div className="advisor-tools"><span className={`manual-source ${data?.snapshot.demo_data ? 'demo-source' : ''}`}>{data?.snapshot.demo_data ? 'Demo data' : source === 'sample' ? 'Synthetic demo data' : 'Manual Stage 5 records'}</span><button className="secondary-button" type="button" onClick={() => window.print()}>Print consulting report</button></div></div>
    <section className="card advisor-scope">
      <div><b>Evidence scope</b><span>{data?.snapshot.data_source ?? 'Stage 5 production records'}</span></div>
      <label>From<input type="date" value={startDate} max={endDate} onChange={e => setStartDate(e.target.value)} /></label>
      <label>To<input type="date" value={endDate} min={startDate} onChange={e => setEndDate(e.target.value)} /></label>
      <label>Source<select value={source} onChange={e => setSource(e.target.value as 'entered' | 'sample')}><option value="entered">Manual entries</option><option value="sample">Synthetic sample</option></select></label>
      <label>Line<input value={lineName} onChange={e => setLineName(e.target.value)} placeholder="All lines" /></label>
      <label>Product<input value={productName} onChange={e => setProductName(e.target.value)} placeholder="All products" /></label>
      <a className="secondary-button" href={exportUrl} download>Source CSV</a>
    </section>
    {data?.snapshot.demo_data && <div className="message sample-message advisor-demo-banner"><b>Demo data.</b> This is a manually entered test fixture or synthetic example, not verified factory evidence. Recommendations are prompts to investigate, not diagnoses.</div>}
    {error && <div role="alert" className="message error">{error}</div>}
    {loading && <div className="card table-state"><span className="spinner" /> Loading Stage 5 evidence…</div>}
    {!loading && data && <>
      <section className="advisor-report" aria-label="Consulting report">
        <div className="card advisor-summary">
          <div className="section-head"><div><span className="eyebrow">EVIDENCE → RECOMMENDATION</span><h2>{rec?.title}</h2><p>{rec?.observation}</p></div><span className="advisor-record-count">{data.snapshot.record_count} {data.snapshot.record_count === 1 ? 'shift' : 'shifts'}</span></div>
          {rec?.status === 'insufficient_data' ? <div className="advisor-empty">Not enough data for a recommendation. No previous recommendation or totals are carried into this scope.</div> : <>
            <div className="advisor-kpis"><div><span>Availability</span><b>{percent(totals?.availability_pct ?? null)}</b></div><div><span>Performance</span><b>{percent(totals?.performance_pct ?? null)}</b></div><div><span>Quality</span><b>{percent(totals?.quality_pct ?? null)}</b></div><div><span>OEE</span><b>{percent(totals?.oee_pct ?? null)}</b></div><div><span>Run time</span><b>{totals?.run_minutes ?? 0} min</b></div><div><span>Rejects</span><b>{totals?.rejected_units ?? 0}</b></div></div>
            <div className="advisor-evidence"><b>Evidence</b><ul>{rec?.evidence.map((item, index) => <li key={index}>{item}</li>)}</ul>{rec?.record_refs.length ? <span>Stage 5 record references: {rec.record_refs.map(id => id == null ? 'record' : `#${id}`).join(', ')}</span> : null}</div>
            <div className="advisor-caveat"><b>Limitation</b><p>{rec?.limitation}</p></div>
            {rec?.status === 'matched' && <div className="advisor-action"><div><span className="eyebrow">RECOMMENDED CHECK</span><p>{rec.next_action}</p></div><div><b>Owner</b><span>{rec.owner}</span></div><div><b>Follow-up KPI</b><span>{rec.follow_up_kpi}</span></div></div>}
          </>}
          <div className="advisor-source-foot">Source: Stage 5 {data.snapshot.source} records · {data.snapshot.start_date} to {data.snapshot.end_date} · {data.snapshot.line_name || 'all lines'} · {data.snapshot.product_name || 'all products'} · <a href={data.snapshot.source_summary_url}>source summary</a></div>
        </div>
        {rec?.status !== 'insufficient_data' && <section className="card advisor-ranked"><div className="section-head"><div><span className="eyebrow">PRIORITIZED NEXT STEPS</span><h2>Ranked actions</h2><p>Start with evidence checks before choosing or costing a fix.</p></div></div><ol><li><b>First to try · verify the stop evidence</b><span>{rec?.next_action}</span><small>Owner: {rec?.owner}</small></li><li><b>Then · decide whether a pilot is justified</b><span>Proceed only if comparable stop records verify a repeat issue; have maintenance approve one safe, line-specific change.</span><small>Owner: Maintenance lead</small></li><li><b>In parallel · classify quality rejects</b><span>Ask QA to classify the 20 rejected units independently. The single test shift does not show that the stop caused the rejects.</span><small>Owner: QA lead</small></li></ol></section>}
        <section className="card advisor-assessment"><div className="section-head"><div><span className="eyebrow">SME PROCESS ASSESSMENT</span><h2>Questions to verify onsite</h2><p>No maturity score is inferred from this demo record.</p></div></div>
          <div className="assessment-grid">{data.assessment.map(item => <article key={item.area}><h3>{item.area}</h3><dl><dt>Known</dt><dd>{item.known}</dd><dt>Unknown</dt><dd>{item.unknown}</dd><dt>Verify onsite</dt><dd>{item.verify}</dd><dt>Ask</dt><dd>{item.ask}</dd></dl></article>)}</div>
        </section>
        <section className="card advisor-roi"><div className="section-head"><div><span className="eyebrow">SCENARIO CALCULATOR</span><h2>Estimated savings assumptions</h2><p>These are editable assumptions, separate from the dashboard baseline. Agree hourly value with the factory; do not count both extra output and avoided cost for the same time.</p></div></div>
          <div className="roi-fields">
            <label>Recovered minutes per shift<input aria-label="Recovered minutes per shift" type="number" min="0.01" max={recoverable || undefined} step="any" value={roi.recovered_minutes_per_shift} onChange={e => { setRoi(v => ({ ...v, recovered_minutes_per_shift: e.target.value })); setRoiResult(null) }} /><small>Per-shift evidence ceiling: {recoverable} min</small></label>
            <label>Comparable shifts per month<input aria-label="Comparable shifts per month" type="number" min="0.01" step="any" value={roi.comparable_shifts_per_month} onChange={e => { setRoi(v => ({ ...v, comparable_shifts_per_month: e.target.value })); setRoiResult(null) }} /></label>
            <label>Value per recovered hour (€)<input aria-label="Value per recovered hour" type="number" min="0" step="any" value={roi.value_per_recovered_hour} onChange={e => { setRoi(v => ({ ...v, value_per_recovered_hour: e.target.value })); setRoiResult(null) }} /></label>
            <label>One-time cost (€)<input aria-label="One-time cost" type="number" min="0" step="any" value={roi.one_time_cost} onChange={e => { setRoi(v => ({ ...v, one_time_cost: e.target.value })); setRoiResult(null) }} /></label>
            <label>Monthly running cost (€)<input aria-label="Monthly running cost" type="number" min="0" step="any" value={roi.monthly_running_cost} onChange={e => { setRoi(v => ({ ...v, monthly_running_cost: e.target.value })); setRoiResult(null) }} /></label>
          </div>
          <button type="button" className="primary-button" onClick={() => void calculateScenarios()} disabled={roiBusy}>{roiBusy ? 'Calculating…' : 'Calculate ROI scenarios'}</button>
          {roiError && <div role="alert" className="message error">{roiError}</div>}
          {roiResult && <><div className="roi-table-wrap"><table className="roi-table"><thead><tr><th>Scenario</th><th>Minutes / shift</th><th>Gross / month</th><th>Net / month</th><th>Payback</th><th>Simple first-year ROI</th></tr></thead><tbody>{roiResult.scenarios.map(item => <tr key={item.label}><th>{item.label}</th><td>{item.recovered_minutes_per_shift}</td><td>€{item.gross_monthly_benefit.toFixed(2)}</td><td>€{item.net_monthly_benefit.toFixed(2)}</td><td>{item.payback_months == null ? 'No payback under these assumptions' : `${item.payback_months} months`}</td><td>{item.simple_first_year_roi_pct == null ? 'Not applicable' : `${item.simple_first_year_roi_pct}%`}</td></tr>)}</tbody></table></div><p className="roi-note">{roiResult.note} Gross = minutes × shifts ÷ 60 × €/hour. Net subtracts monthly running cost. Payback = one-time cost ÷ net; first-year ROI assumes 12 full months, before tax, discounting, or ramp-up.</p></>}
        </section>
        <section className="card advisor-pilot"><div className="section-head"><div><span className="eyebrow">PILOT PLAN</span><h2>Verify first, then test one fix</h2><p>Do not authorize a maintenance change from this test shift alone.</p></div></div>
          <ol><li><b>Baseline · next 10 comparable shifts</b><span>Shift lead logs consistent stop times, reason, station and notes; maintenance lead compares work orders.</span><small>Owner: Shift lead + maintenance lead · KPI: fault minutes per comparable shift and reason-code completeness.</small></li><li><b>Choose and approve one pilot</b><span>Only after a repeat issue is verified, maintenance proposes one safe fix for one line.</span><small>Owner: Maintenance lead · agree a pilot window with the plant manager; validate one-time and running costs, safety review, and operational risks before starting.</small></li><li><b>Compare equivalent shifts</b><span>Plant manager compares before/after downtime, availability and rejects for like-for-like shifts.</span><small>Decision: expand only if downtime improves, quality and safety do not worsen, and measured benefit supports cost; otherwise revise or stop.</small></li></ol>
          <p className="advisor-limit">Limitations: one test shift does not establish a trend, root cause, causal link to rejects, or achievable savings. The calculator is an assumption-based illustration, not a quotation or commitment.</p>
        </section>
      </section>
    </>}
  </div>
}

function HistoryScreen({ runs, loading, error, onRefresh, onReview }: { runs:Run[]; loading:boolean; error:string; onRefresh:()=>Promise<void>; onReview:(id:number)=>Promise<void> }) {
  const [filter,setFilter] = useState<'all'|'quality'|'maintenance'>('all'), [reviewing,setReviewing] = useState<number|null>(null)
  const visible = runs.filter(r=>filter==='all'||r.kind===filter)
  async function review(id:number){setReviewing(id);try{await onReview(id)}finally{setReviewing(null)}}
  return <section className="card history-card"><div className="section-head history-head"><div><span className="eyebrow">PREDICTION LOG</span><h2>Past model runs</h2><p>AI results stay pending until a person marks them reviewed.</p></div><button className="secondary-button" onClick={()=>void onRefresh()}><Icon name="history"/> Refresh</button></div>
    <div className="history-toolbar"><div className="filter-tabs">{(['all','quality','maintenance'] as const).map(f=><button key={f} onClick={()=>setFilter(f)} className={filter===f?'selected':''}>{f==='all'?'All runs':f==='quality'?'Quality':'Maintenance'}<span>{f==='all'?runs.length:runs.filter(r=>r.kind===f).length}</span></button>)}</div><span className="history-count">{runs.filter(r=>r.review_status==='pending').length} awaiting review</span></div>
    {error&&<div role="alert" className="message error">{error}</div>}
    {loading?<div className="table-state"><span className="spinner"/>Loading saved runs…</div>:visible.length===0?<div className="empty-history"><div className="round-icon purple"><Icon name="history"/></div><b>No saved runs yet</b><p>Predictions from Quality Inspection and Predictive Maintenance will show here.</p></div>:<div className="run-list">{visible.map(r=><article className="run-row" key={r.id}>
      <div className={`run-kind-icon ${r.kind}`}><Icon name={r.kind==='quality'?'quality':'maintenance'}/></div>
      {r.image_url&&<img className="run-thumb" src={`/api/runs/${r.id}/image`} alt="Uploaded bottle"/>}
      <div className="run-main"><div className="run-title"><b>{r.kind==='quality'?'Bottle inspection':'Machine reading screen'}</b><span>#{r.id}</span></div><div className="run-meta"><span><Icon name="clock"/>{new Date(r.created_at).toLocaleString()}</span><span>{r.kind==='quality'?String(r.input.filename??'Bottle image'):`Type ${String(r.input.machine_type)} · ${String(r.input.rotational_speed_rpm)} rpm · ${String(r.input.torque_nm)} Nm`}</span></div></div>
      <div className="run-outcome"><Badge flagged={r.result.flagged} kind={r.kind}/>{r.kind==='maintenance'&&<small>Score {(r.result.model_score!*100).toFixed(1)}%</small>}</div>
      <div className="run-review">{r.review_status==='reviewed'?<span className="reviewed"><Icon name="check"/> Reviewed</span>:<button className="review-button" onClick={()=>void review(r.id)} disabled={reviewing===r.id}>{reviewing===r.id?<span className="spinner"/>:'Mark reviewed'}</button>}</div>
    </article>)}</div>}
    <div className="history-footnote"><span className="note-icon">i</span>Marked reviewed means a person has checked the result. It does not record whether a defect or failure was confirmed.</div>
  </section>
}

export default App
