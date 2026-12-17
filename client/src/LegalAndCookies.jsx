import React, {useEffect,useState} from 'react';
import {api} from './api';

const PREFERENCE_KEY='sportstat_optional_cookies_v1';

export function CookieBanner(){
  const [choice,setChoice]=useState(()=>{
    try{return localStorage.getItem(PREFERENCE_KEY)}catch{return null}
  });
  const [details,setDetails]=useState(false);
  if(choice!==null)return null;
  function choose(value){
    try{localStorage.setItem(PREFERENCE_KEY,value)}catch{}
    setChoice(value);
    // No third-party analytics/marketing scripts are included in this version,
    // even if the user permits optional categories. Nothing is loaded before consent.
  }
  return <section className="ss-cookie-banner" role="dialog" aria-label="Настройки файлов cookie" aria-modal="false">
    <div><strong>Файлы cookie и конфиденциальность</strong>
      <p>SportStat использует необходимые cookies для безопасного входа и CSRF-защиты. Аналитические и рекламные счётчики сейчас не установлены. Ты можешь запретить необязательные cookies.</p>
      {details&&<div className="ss-cookie-details"><p><b>Необходимые:</b> HttpOnly refresh-сессия и токен CSRF для защиты запросов. Без них вход не будет работать.</p><p><b>Аналитические/маркетинговые:</b> не подключены и не устанавливаются. Выбор сохраняется только в браузере.</p><a href="/privacy">Политика обработки данных</a></div>}
    </div>
    <div className="ss-cookie-actions"><button type="button" className="ss-cookie-link" onClick={()=>setDetails(!details)}>{details?'Скрыть сведения':'Подробнее'}</button><button type="button" className="ss-cookie-secondary" onClick={()=>choose('necessary')}>Только необходимые</button><button type="button" className="ss-cookie-primary" onClick={()=>choose('allow_optional')}>Разрешить необязательные</button></div>
  </section>;
}
export function LegalFooter(){
  return <footer className="ss-global-footer">
    <nav aria-label="Правовые документы"><a href="/privacy">Политика конфиденциальности</a><a href="/consent">Согласие на обработку ПДн</a><a href="/terms">Пользовательское соглашение</a><a href="/cookies">Cookies</a></nav>
    <small>SportStat · Учебный проект. Реальные реквизиты оператора указываются перед публикацией.</small>
  </footer>;
}
const PAGES={
  '/privacy': ['Политика обработки персональных данных','policy'],
  '/consent':['Отдельное согласие на обработку персональных данных','personal_data'],
  '/terms':['Пользовательское соглашение','terms'],
  '/cookies':['Использование файлов cookie','cookies']
};
export const isLegalPage=(path)=>Boolean(PAGES[path]);
export function LegalPage({path}){
  const [docs,setDocs]=useState(null),[error,setError]=useState('');
  useEffect(()=>{api('/privacy/documents').then(setDocs).catch(e=>setError(e.message))},[]);
  const [title,key]=PAGES[path]||PAGES['/privacy'];
  return <main className="ss-legal-page"><div className="ss-legal-card"><div className="ss-legal-head"><a href="/" className="ss-legal-brand">SPORTSTAT</a><span>Учебная веб-платформа</span></div><h1>{title}</h1>
    {error&&<p role="alert">{error}</p>}
    {!docs&&<p>Загрузка документа…</p>}
    {docs&&(key==='cookies'?<div className="ss-cookie-details"><p>Необходимые cookies: <b>sportstat_refresh</b> (HttpOnly, SameSite=Lax) и <b>sportstat_csrf</b>. На HTTPS также включён Secure.</p><p>Они используются для входа и защиты от CSRF. Аналитические и маркетинговые cookies отсутствуют, внешние счётчики не подключены.</p><p>Сделанный выбор необязательных cookies хранится в localStorage, его можно сбросить кнопкой ниже.</p><button className="ss-cookie-secondary" onClick={()=>{try{localStorage.removeItem(PREFERENCE_KEY)}catch{}window.location.reload()}}>Изменить выбор</button></div>:
      <><pre className="ss-legal-text">{docs[key]}</pre><div className="ss-legal-operator"><b>Данные оператора:</b><p>{docs.operator.name} · {docs.operator.group}</p><p>{docs.operator.address} · {docs.operator.email}</p><p>Для публичного запуска реквизиты должны быть заменены на настоящие.</p></div></>)}
    <a className="ss-legal-back" href="/">Вернуться в SportStat</a></div></main>;
}
