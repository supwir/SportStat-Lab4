// Access token is kept in JS memory only; never in localStorage/sessionStorage.
// A short-lived token is restored from an HttpOnly refresh cookie on reload.
const API_BASE = import.meta.env.VITE_API_URL || '/api';
let accessToken = '';
let refreshPromise = null;
export const getToken = () => accessToken;
export const setToken = (token) => {accessToken = token || '';};

function csrfCookie() {
  const cookie = document.cookie.split('; ').find(x => x.startsWith('sportstat_csrf='));
  return cookie ? decodeURIComponent(cookie.substring('sportstat_csrf='.length)) : '';
}
function headersFor(path, opts) {
  const isFile=opts.body instanceof FormData;
  const headers={...(opts.headers || {})};
  if (!isFile && opts.body !== undefined) headers['Content-Type']='application/json';
  if (getToken() && path !== '/auth/refresh') headers.Authorization=`Bearer ${getToken()}`;
  if (['/auth/refresh','/auth/logout'].includes(path) && csrfCookie()) headers['X-CSRF-Token']=csrfCookie();
  return headers;
}
async function request(path, opts={}) {
  const isFile=opts.body instanceof FormData;
  let response;
  try {
    response=await fetch(API_BASE+path,{
      ...opts,
      credentials:'same-origin',
      headers: headersFor(path,opts),
      body: opts.body===undefined ? undefined : isFile ? opts.body : JSON.stringify(opts.body)
    });
  } catch(e) {throw new Error('Не удалось подключиться к серверу. Проверьте, запущен ли backend.');}
  if(response.status===204)return null;
  const data=await response.json().catch(()=>({}));
  if(!response.ok){
    const msg=Array.isArray(data.detail) ? data.detail.map(d=>d.msg).join('; ') : data.error || data.detail || `Ошибка ${response.status}`;
    const err=new Error(msg);err.status=response.status;throw err;
  }
  return data;
}
export async function restoreSession(){
  if(!refreshPromise){
    refreshPromise=request('/auth/refresh',{method:'POST'}).then(data=>{
      if(data?.access_token)setToken(data.access_token);
      return data;
    }).finally(()=>{refreshPromise=null;});
  }
  return refreshPromise;
}
export async function api(path,opts={}){
  try{return await request(path,opts);}
  catch(err){
    if(err.status!==401 || path.startsWith('/auth/') || path.startsWith('/privacy/documents')) throw err;
    try{await restoreSession();}catch(e){setToken('');throw err;}
    return request(path,opts);
  }
}
