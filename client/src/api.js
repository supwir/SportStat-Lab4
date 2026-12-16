const API_BASE = import.meta.env.VITE_API_URL || '/api';
export function getToken(){return sessionStorage.getItem('sportstat_token') || ''}
export function setToken(token){if(token)sessionStorage.setItem('sportstat_token',token);else sessionStorage.removeItem('sportstat_token')}
export async function api(path, opts={}) {
  const isFile=opts.body instanceof FormData;
  const headers={...opts.headers};
  if (!isFile && opts.body!==undefined) headers['Content-Type']='application/json';
  if (getToken()) headers.Authorization=`Bearer ${getToken()}`;
  let response;
  try {
    response=await fetch(API_BASE+path,{...opts,headers,body: opts.body===undefined ? undefined : isFile ? opts.body : JSON.stringify(opts.body)});
  }catch(e){throw new Error('Не удалось подключиться к серверу. Проверьте, запущен ли backend.')}
  if (response.status===204)return null;
  const data=await response.json().catch(()=>({}));
  if(!response.ok){
    const msg=Array.isArray(data.detail) ? data.detail.map(d=>d.msg).join('; ') : data.error || data.detail || `Ошибка ${response.status}`;
    const err=new Error(msg);err.status=response.status;throw err;
  }
  return data;
}
