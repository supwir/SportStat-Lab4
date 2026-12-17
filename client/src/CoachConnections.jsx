import React, {useCallback, useEffect, useState} from 'react';
import {api} from './api';
import {
  Activity, ArrowRight, BookOpen, Check, CheckCircle2, Clock3, Dumbbell,
  Eye, EyeOff, LockKeyhole, LogOut, MessageSquareText, Search, ShieldCheck,
  ShieldOff, Trophy, UserPlus, UsersRound, X
} from 'lucide-react';

const STATUS = {
  pending: 'Ожидает подтверждения',
  accepted: 'Подключён',
  declined: 'Тренер отклонил запрос',
  revoked: 'Доступ отозван'
};
const formatDate = (value) => value ? new Date(value).toLocaleDateString('ru-RU', {day:'2-digit', month:'long', year:'numeric'}) : '';

function Notice({text, error=false}) {
  return text ? <div className={'cc-notice '+(error?'error':'')} role="status">{error?<X size={17}/>:<CheckCircle2 size={17}/>}<span>{text}</span></div> : null;
}
function Initials({name}) {
  return <div className="cc-avatar">{(name||'П').trim().split(/\s+/).slice(0,2).map(s=>s[0]).join('').toUpperCase()}</div>;
}
function LinkStatus({status}) {
  return <span className={'cc-status '+status}>{STATUS[status]||status}</span>;
}

/** Athlete: initiates requests and explicitly controls two independent scopes. */
export function AthleteCoachPage() {
  const [links,setLinks]=useState([]);
  const [query,setQuery]=useState('');
  const [results,setResults]=useState([]);
  const [busy,setBusy]=useState('');
  const [error,setError]=useState('');
  const [message,setMessage]=useState('');
  const [expanded,setExpanded]=useState(null);
  const [advice,setAdvice]=useState([]);
  const [history,setHistory]=useState([]);
  const [loading,setLoading]=useState(true);

  const reload = useCallback(async () => {
    const data=await api('/my/coaches');
    setLinks(data);
  },[]);

  useEffect(()=>{
    reload().catch(e=>setError(e.message)).finally(()=>setLoading(false));
  },[reload]);

  async function run(key, operation, success) {
    setBusy(key);setError('');setMessage('');
    try {await operation();await reload();setMessage(success);} catch(e){setError(e.message);} finally{setBusy('');}
  }
  async function searchCoaches(e) {
    e.preventDefault();
    if(query.trim().length<2) {setError('Введите минимум два символа имени тренера');return;}
    setBusy('search');setError('');setResults([]);
    try{setResults(await api('/coaches?search='+encodeURIComponent(query.trim())));}
    catch(e){setError(e.message);}finally{setBusy('');}
  }
  function requestCoach(coachId) {
    run(coachId,()=>api('/coach-links',{method:'POST',body:{coach_id:coachId}}),'Запрос отправлен тренеру.');
  }
  function changePermission(link,trainings,competitions) {
    run(link.id,()=>api('/coach-links/'+link.id+'/permissions',{
      method:'PUT',body:{share_trainings:trainings,share_competitions:competitions}
    }),'Права просмотра обновлены.');
  }
  function revoke(link) {
    if(!window.confirm('Отозвать доступ тренера? Он сразу потеряет возможность просматривать ваши записи.')) return;
    run(link.id,()=>api('/coach-links/'+link.id+'/revoke',{method:'POST'}),'Связь закрыта, доступ отозван.');
  }
  async function showDetails(link) {
    if(expanded===link.id) {setExpanded(null);return;}
    setExpanded(link.id);setAdvice([]);setHistory([]);setError('');
    try{
      const [a,h]=await Promise.all([
        api('/coach-links/'+link.id+'/recommendations'),
        api('/my/coaches/'+link.id+'/permissions-history')
      ]);
      setAdvice(a);setHistory(h);
    }catch(e){setError(e.message);}
  }

  return <section className="cc-page">
    <div className="cc-heading">
      <div><div className="eyebrow">РАЗРЕШЁННОЕ СОТРУДНИЧЕСТВО</div><h1>Мои тренеры</h1>
        <p>Подключайте тренеров и сами решайте, какими записями делиться.</p></div>
      <span className="cc-heading-icon"><UsersRound size={28}/></span>
    </div>
    <div className="cc-privacy"><ShieldCheck size={23}/><div><strong>Доступ только по вашему решению</strong>
      <p>После подтверждения запроса тренер ничего не видит. Вы отдельно разрешаете тренировки и соревнования. Рост, вес и пульс тренеру не передаются. Текст заметок к разрешённым записям будет ему виден — не указывайте в них медицинские сведения.</p></div></div>
    <section className="cc-panel">
      <div className="cc-section-title"><Search size={20}/><h2>Найти тренера</h2></div>
      <p className="cc-muted">Тренеры появляются в поиске, только когда сами включили эту возможность.</p>
      <form className="cc-search" onSubmit={searchCoaches}>
        <input aria-label="Имя тренера" placeholder="Введите имя или фамилию тренера" maxLength={60}
          value={query} onChange={e=>setQuery(e.target.value)}/>
        <button className="cc-btn primary" disabled={busy==='search'||query.trim().length<2} type="submit"><Search size={17}/> Найти</button>
      </form>
      {results.length>0&&<div className="cc-list">{results.map(c=>{
        const existing=links.find(l=>l.peer_id===c.id);
        return <div className="cc-person" key={c.id}><Initials name={c.full_name}/><div className="cc-person-text"><strong>{c.full_name}</strong><small>Профиль тренера</small></div>
          {existing&&['pending','accepted'].includes(existing.status)?<LinkStatus status={existing.status}/>:
          <button className="cc-btn" disabled={Boolean(busy)} onClick={()=>requestCoach(c.id)}><UserPlus size={16}/> Отправить запрос</button>}
        </div>;
      })}</div>}
      {busy==='search'&&<p className="cc-muted">Поиск…</p>}
      {!busy&&query.length>=2&&results.length===0&&<p className="cc-muted">Введите имя и нажмите «Найти». Если совпадений нет, попросите тренера включить видимость.</p>}
    </section>
    {error&&<Notice text={error} error/>}
    {message&&<Notice text={message}/>}
    <section className="cc-panel">
      <div className="cc-section-title"><UsersRound size={20}/><h2>Мои подключения</h2><span className="cc-counter">{links.length}</span></div>
      {loading?<p className="cc-muted">Загрузка...</p> : links.length===0?<div className="cc-empty">Пока нет подключённых тренеров. Найдите тренера выше и отправьте запрос.</div>:
      <div className="cc-list">{links.map(link=><article className="cc-link" key={link.id}>
        <div className="cc-person"><Initials name={link.peer_name}/><div className="cc-person-text"><strong>{link.peer_name}</strong><small>Запрос от {formatDate(link.created_at)}</small></div><LinkStatus status={link.status}/></div>
        {link.status==='accepted'&&<div className="cc-permissions">
          <strong><LockKeyhole size={17}/> Разрешения тренеру</strong>
          <label><input type="checkbox" checked={link.share_trainings} disabled={Boolean(busy)} onChange={e=>changePermission(link,e.target.checked,link.share_competitions)}/><span>Показывать мои тренировки, упражнения и заметки</span></label>
          <label><input type="checkbox" checked={link.share_competitions} disabled={Boolean(busy)} onChange={e=>changePermission(link,link.share_trainings,e.target.checked)}/><span>Показывать результаты соревнований и заметки</span></label>
          {!link.share_trainings&&!link.share_competitions&&<p className="cc-muted">Пока не разрешён ни один тип записей.</p>}
        </div>}
        <div className="cc-actions">
          <button className="cc-btn secondary" onClick={()=>showDetails(link)}><BookOpen size={16}/>{expanded===link.id?'Скрыть':'Рекомендации и история'}</button>
          {['accepted','pending'].includes(link.status)&&<button className="cc-btn danger" disabled={Boolean(busy)} onClick={()=>revoke(link)}><ShieldOff size={16}/> {link.status==='pending'?'Отменить запрос':'Отозвать доступ'}</button>}
          {['declined','revoked'].includes(link.status)&&<button className="cc-btn" disabled={Boolean(busy)} onClick={()=>requestCoach(link.peer_id)}><UserPlus size={16}/> Отправить запрос снова</button>}
        </div>
        {expanded===link.id&&<div className="cc-subsection"><h3>Рекомендации тренера</h3>
          {advice.length?advice.map(x=><div className="cc-advice" key={x.id}><strong>{x.title}</strong><small>{formatDate(x.created_at)}</small><p>{x.body}</p></div>):<p className="cc-muted">Рекомендаций пока нет.</p>}
          <h3>История разрешений</h3>{history.map((h,i)=><div className="cc-history" key={i}><span>{formatDate(h.at)}</span><span>{h.action==='revoked'?'Доступ отозван':h.action==='permissions_changed'?'Изменены разрешения':h.action==='accepted'?'Запрос принят':h.action==='declined'?'Запрос отклонён':'Запрос отправлен'}</span><small>{h.share_trainings?'Тренировки · ':''}{h.share_competitions?'Соревнования':''}{!h.share_trainings&&!h.share_competitions?'Без доступа':''}</small></div>)}</div>}
      </article>)}</div>}
    </section>
  </section>;
}

/** Coach: can accept incoming requests, see scoped activities, and advise. */
export function CoachDashboard({user,onLogout,footer}) {
  const [settings,setSettings]=useState(null);
  const [links,setLinks]=useState([]);
  const [activeId,setActiveId]=useState(null);
  const [summary,setSummary]=useState(null);
  const [records,setRecords]=useState([]);
  const [advice,setAdvice]=useState([]);
  const [title,setTitle]=useState('');
  const [body,setBody]=useState('');
  const [busy,setBusy]=useState('');
  const [error,setError]=useState('');
  const [message,setMessage]=useState('');
  const [loading,setLoading]=useState(true);

  const reload=useCallback(async()=>{
    const [list,s]=await Promise.all([api('/coach/links'),api('/coach/settings')]);
    setLinks(list);setSettings(s);
    if(!list.some(l=>l.id===activeId)) {setActiveId(null);setSummary(null);setRecords([]);setAdvice([]);}
  },[activeId]);

  useEffect(()=>{reload().catch(e=>setError(e.message)).finally(()=>setLoading(false));},[reload]);

  async function run(key,operation,success){
    setBusy(key);setError('');setMessage('');
    try{await operation();await reload();setMessage(success);}
    catch(e){setError(e.message);}finally{setBusy('');}
  }
  async function selectAthlete(link){
    setActiveId(link.id);setError('');setSummary(null);setRecords([]);setAdvice([]);
    if(!link.share_trainings&&!link.share_competitions)return;
    try{
      const [sum,list,tips]=await Promise.all([
        api('/coach/athletes/'+link.peer_id+'/summary'),
        api('/coach/athletes/'+link.peer_id+'/activities'),
        api('/coach-links/'+link.id+'/recommendations')
      ]);
      setSummary(sum);setRecords(list);setAdvice(tips);
    }catch(e){setError(e.message);}
  }
  async function sendAdvice(e){
    e.preventDefault();const link=links.find(l=>l.id===activeId);if(!link)return;
    setBusy('advice');setError('');setMessage('');
    try{
      await api('/coach-links/'+link.id+'/recommendations',{method:'POST',body:{title,body}});
      setTitle('');setBody('');setAdvice(await api('/coach-links/'+link.id+'/recommendations'));
      setMessage('Рекомендация отправлена спортсмену.');
    }catch(e){setError(e.message);}finally{setBusy('');}
  }
  const pending=links.filter(x=>x.status==='pending');
  const connected=links.filter(x=>x.status==='accepted');
  const selected=connected.find(x=>x.id===activeId);

  return <div className="cc-coach-shell">
    <header className="cc-coach-header"><div className="cc-coach-brand"><span className="cc-logo"><Activity size={25}/></span><strong>SPORT<span>STAT</span></strong><small>Кабинет тренера</small></div>
      <div className="cc-coach-actions"><span>{user.full_name}</span><button className="cc-btn secondary" onClick={onLogout}><LogOut size={17}/> Выйти</button></div></header>
    <main className="cc-page cc-coach-main">
      <div className="cc-heading"><div><div className="eyebrow">НАСТАВНИЧЕСТВО</div><h1>Мои спортсмены</h1><p>Просматривайте только те данные, которые вам разрешил спортсмен.</p></div><span className="cc-heading-icon"><UsersRound size={28}/></span></div>
      <div className="cc-privacy"><ShieldCheck size={24}/><div><strong>Доступ по разрешению спортсмена</strong><p>Принятие запроса само по себе не даёт доступа к дневнику. Тренировки и соревнования разрешаются отдельно. Рост, вес и пульс не отображаются.</p></div></div>
      {error&&<Notice text={error} error/>}{message&&<Notice text={message}/>}
      <section className="cc-panel"><div className="cc-section-title"><Eye size={21}/><h2>Мой профиль в поиске</h2></div>
        <p className="cc-muted">Пока вы не включите видимость, спортсмены не смогут найти вас по имени и отправить новый запрос.</p>
        {settings&&<label className="cc-switch"><input type="checkbox" checked={settings.discoverable} disabled={Boolean(busy)} onChange={e=>run('setting',()=>api('/coach/settings',{method:'PUT',body:{discoverable:e.target.checked}}),e.target.checked?'Профиль доступен для поиска.':'Профиль скрыт из поиска.')}/><span>{settings.discoverable?<><Eye size={17}/> Показывать меня в поиске тренеров</>:<><EyeOff size={17}/> Не показывать меня в поиске</>}</span></label>}
      </section>
      <section className="cc-panel"><div className="cc-section-title"><UserPlus size={21}/><h2>Запросы на подключение</h2><span className="cc-counter">{pending.length}</span></div>
        {loading?<p className="cc-muted">Загрузка…</p>:pending.length===0?<div className="cc-empty">Новых запросов пока нет.</div>:
        <div className="cc-list">{pending.map(link=><div className="cc-person" key={link.id}><Initials name={link.peer_name}/><div className="cc-person-text"><strong>{link.peer_name}</strong><small>Запрос {formatDate(link.created_at)}</small></div>
          <button className="cc-btn primary" disabled={Boolean(busy)} onClick={()=>run(link.id,()=>api('/coach-links/'+link.id+'/respond',{method:'POST',body:{action:'accept'}}),'Запрос принят. Теперь спортсмен может разрешить просмотр записей.')}><Check size={16}/> Принять</button>
          <button className="cc-btn danger" disabled={Boolean(busy)} onClick={()=>run(link.id,()=>api('/coach-links/'+link.id+'/respond',{method:'POST',body:{action:'decline'}}),'Запрос отклонён.')}><X size={16}/> Отклонить</button>
        </div>)}</div>}
      </section>
      <section className="cc-panel"><div className="cc-section-title"><UsersRound size={21}/><h2>Подключённые спортсмены</h2><span className="cc-counter">{connected.length}</span></div>
        {connected.length===0?<div className="cc-empty">После принятия запросов спортсмены появятся здесь.</div>:<div className="cc-list">{connected.map(link=><button type="button" className={'cc-athlete-select '+(activeId===link.id?'selected':'')} key={link.id} onClick={()=>selectAthlete(link)}>
          <Initials name={link.peer_name}/><span><strong>{link.peer_name}</strong><small>{link.share_trainings?'Тренировки · ':''}{link.share_competitions?'Соревнования':''}{!link.share_trainings&&!link.share_competitions?'Ожидает разрешения на просмотр':''}</small></span><ArrowRight size={19}/></button>)}</div>}
      </section>
      {selected&&<section className="cc-panel cc-details"><div className="cc-section-title"><BookOpen size={21}/><h2>Дневник: {selected.peer_name}</h2></div>
        {!selected.share_trainings&&!selected.share_competitions?<div className="cc-empty"><LockKeyhole size={28}/><p>Спортсмен подтвердил связь, но пока не разрешил просмотр записей.</p></div>:
        <>
          {summary&&<div className="cc-stats"><div><span>Разрешённые записи</span><strong>{summary.total_activities}</strong></div><div><span>Тренировки</span><strong>{summary.trainings}</strong></div><div><span>Соревнования</span><strong>{summary.competitions}</strong></div></div>}
          <h3>Недавние записи</h3>{records.length===0?<div className="cc-empty">Разрешённых записей пока нет.</div>:<div className="cc-list">{records.map(a=><article className="cc-record" key={a.id}><div className="cc-record-title">{a.activity_type==='competition'?<Trophy size={18}/>:<Dumbbell size={18}/>}<strong>{a.title}</strong><span>{formatDate(a.occurred_at)}</span></div>
            <p>{a.sport_name} {a.duration_min?`· ${a.duration_min} мин`:''}</p>
            {a.competition_result&&<p>Результат: {a.competition_result.discipline} — {a.competition_result.result_value} {a.competition_result.unit}{a.competition_result.place?`, ${a.competition_result.place}-е место`:''}</p>}
            {a.metrics?.length>0&&<p>Показатели: {a.metrics.map(m=>`${m.metric_type}: ${m.value} ${m.unit}`).join(' · ')}</p>}
            {a.exercises?.length>0&&<p>Упражнения: {a.exercises.map(ex=>ex.exercise_name).join(', ')}</p>}
            {a.note&&<p className="cc-quote">Заметка: {a.note}</p>}
          </article>)}</div>}
          <h3>Мои рекомендации</h3>{advice.length===0?<p className="cc-muted">Пока рекомендаций нет.</p>:
          <div className="cc-list">{advice.map(r=><div className="cc-advice" key={r.id}><strong>{r.title}</strong><small>{formatDate(r.created_at)}</small><p>{r.body}</p></div>)}</div>}
          <form className="cc-advice-form" onSubmit={sendAdvice}><label>Заголовок рекомендации<input required minLength={2} maxLength={120} value={title} onChange={e=>setTitle(e.target.value)} placeholder="Например, Работа над темпом"/></label>
            <label>Совет спортсмену<textarea required rows={4} minLength={3} maxLength={2000} value={body} onChange={e=>setBody(e.target.value)} placeholder="Конкретная рекомендация по тренировкам"/></label>
            <button type="submit" disabled={busy==='advice'||title.trim().length<2||body.trim().length<3} className="cc-btn primary"><MessageSquareText size={17}/> Отправить рекомендацию</button>
          </form>
        </>}
      </section>}
      <section className="cc-panel cc-account"><h2>Управление аккаунтом</h2>{footer}</section>
    </main>
  </div>;
}
