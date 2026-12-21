"use strict";
const $ = id => document.getElementById(id);
const config = window.LAB_CONFIG;
const base = config.api.replace(/\/$/,"");
const ICONS = {
 box:'<path d="M21 8 12 3 3 8v8l9 5 9-5V8Z"/><path d="m3 8 9 5 9-5M12 13v8M7.5 5.5l9 5"/>',
 dashboard:'<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
 inbox:'<path d="M4 4h16l2 10v6H2v-6L4 4Z"/><path d="M2 14h6l2 3h4l2-3h6"/>',
 history:'<path d="M3 11a9 9 0 1 1 2.7 7M3 4v7h7"/><path d="M12 7v5l3 2"/>',
 clock:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
 check:'<circle cx="12" cy="12" r="9"/><path d="m8 12 3 3 5-6"/>',
 package:'<path d="M3 7h18v14H3zM3 7l2-4h14l2 4M9 7v5h6V7"/>',
 user:'<circle cx="12" cy="8" r="3.5"/><path d="M4 21v-2c0-4 16-4 16 0v2"/>',
 logout:'<path d="M10 3H4v18h6M14 8l4 4-4 4M8 12h10"/>',
 lock:'<rect x="4" y="10" width="16" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/>',
 arrow:'<path d="M4 12h15m-6-6 6 6-6 6"/>',
 chevron:'<path d="m9 5 7 7-7 7"/>',
 refresh:'<path d="M20 7a9 9 0 0 0-15-2L3 8m0-5v5h5M4 17a9 9 0 0 0 15 2l2-3m0 5v-5h-5"/>',
 search:'<circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 5 5"/>',
 plus:'<path d="M12 5v14M5 12h14"/>',
 menu:'<path d="M4 6h16M4 12h16M4 18h16"/>',
 x:'<path d="m6 6 12 12M6 18 18 6"/>'
};
function icon(name){return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+(ICONS[name]||ICONS.box)+'</svg>'}
document.querySelectorAll("[data-icon]").forEach(el=>el.innerHTML=icon(el.dataset.icon));
const escapeHTML = value => String(value??"–").replace(/[&<>"']/g,x=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[x]));
const statusNames={pending:"Menunggu",approved:"Disetujui",rejected:"Ditolak",cancelled:"Dibatalkan",handed_over:"Diserahkan"};
const SESSION_KEY="labdesk.operator.v2";
const actionRoute={method:"PUT",path:"/operator/loans/{loan_id}/action"};
const routes=Object.freeze({
 login:{method:"POST",path:"/operator/login",public:true},
 me:{method:"GET",path:"/operator/me"},
 logout:{method:"POST",path:"/operator/logout"},
 assets:{method:"GET",path:"/operator/assets"},
 loans:{method:"GET",path:"/operator/loans"},
 add:{method:"POST",path:"/assets"},
 approve:actionRoute,reject:actionRoute,handover:actionRoute,cancel:actionRoute
});
const ASSET_SCHEMA={
 type:"object", required:["asset_code","name","total_stock","available_stock"],
 properties:{
   asset_code:{type:"string",minLength:1}, name:{type:"string",minLength:1},
   category:{type:"string",default:""},total_stock:{type:"integer",minimum:0,default:0},
   available_stock:{type:"integer",minimum:0,default:0},condition:{type:"string",default:"Baik"},
   location:{type:"string",default:""}
 }
};
const state={routes,session:null,assets:null,loans:null,errors:{},loading:false,page:"dashboard",loanFilter:"all",historyFilter:"all",generation:0,actionBusy:false};
function schemaOf(schema){return schema||{}}
function errorText(data,status){const detail=data?.detail??data?.message??data?.error;if(Array.isArray(detail))return detail.map(x=>[x.loc?.slice(1).join(" → "),x.msg].filter(Boolean).join(": ")).join("; ");if(typeof detail==="string")return detail;if(detail)return JSON.stringify(detail);return "HTTP "+status}
async function requestUrl(url,options={}){
 let res;
 try{res=await fetch(url,{...options,credentials:"omit",cache:"no-store",signal:options.signal||AbortSignal.timeout(15000)})}catch(e){throw new Error("Tidak dapat menghubungi API "+base+". Pastikan App B berjalan dan CORS mengizinkan port 5501. ("+e.message+")")}
 const text=await res.text();let data=null;try{data=text?JSON.parse(text):null}catch{data=text}
 if(!res.ok){const err=new Error(errorText(data,res.status));err.status=res.status;throw err}
 return {data,headers:res.headers};
}
function pathValues(route,id){return route.path.replace(/\{([^}]+)\}/g,(_,key)=>{if(id===undefined||id===null)throw new Error("ID diperlukan: "+key);return encodeURIComponent(id)})}
async function call(route,{id,body}={}){
 const headers=new Headers();
 if(!route.public){
   if(!state.session?.token){const err=new Error("Operator harus login");err.status=401;throw err}
   headers.set("Authorization","Bearer "+state.session.token);
 }
 if(body!==undefined)headers.set("Content-Type","application/json");
 return requestUrl(base+pathValues(route,id),{method:route.method,headers,body:body===undefined?undefined:JSON.stringify(body)});
}
function setConnection(ok,description){$("login-dot").className="dot "+(ok?"online":"offline");$("api-dot").className="dot "+(ok?"online":"offline");$("login-connection").textContent=description|| (ok?"API App B terhubung":"API App B tidak terhubung");$("api-status").textContent=ok?"API App B terhubung":"Koneksi bermasalah";$("api-address").textContent=base.replace(/^https?:\/\//,"")}
function notice(message,type=""){const el=$("page-notice");el.hidden=!message;el.className="notice "+type;el.textContent=message||""}
function loginError(message){$("login-error").hidden=!message;$("login-error").textContent=message||""}
function toast(message){$("toast-message").textContent=message;$("toast").hidden=false;clearTimeout(toast.timer);toast.timer=setTimeout(()=>$("toast").hidden=true,6500)}
function showApp(){
 $("login-screen").hidden=true;$("app").hidden=false;$("operator-name").textContent=state.session.id;
 $("refresh").disabled=false;go("dashboard");return refresh();
}
function logout(message){
 state.generation++;state.session=null;state.assets=state.loans=null;state.errors={};state.loading=false;state.actionBusy=false;
 sessionStorage.removeItem(SESSION_KEY);sessionStorage.removeItem("labdesk.operator");
 $("app").hidden=true;$("login-screen").hidden=false;$("login-password").value="";
 $("toast").hidden=true;if($("modal").open)$("modal").close();loginError(message||"");
}
async function serverLogout(){
 $("logout").disabled=true;
 try{await call(routes.logout)}catch(e){if(e.status!==401){logout("Sesi lokal telah dihapus, tetapi server tidak dapat dihubungi untuk mengakhiri sesi.");return}}
 finally{$("logout").disabled=false}
 logout();
}
async function verifySession(){
 const {data}=await call(routes.me);
 if(data?.role!=="operator")throw new Error("Role akun bukan operator.");
 state.session.id=data.username||state.session.id;
 sessionStorage.setItem(SESSION_KEY,JSON.stringify(state.session));
}
$("login-form").addEventListener("submit",async e=>{
 e.preventDefault();loginError("");$("login-submit").disabled=true;
 try{
  const username=$("login-id").value.trim(),password=$("login-password").value;
  const {data}=await call(routes.login,{body:{username,password}});
  if(data?.role!=="operator"||typeof data?.access_token!=="string"||!data.access_token)throw new Error("API tidak mengembalikan token operator yang valid.");
  state.session={id:data.username||username,token:data.access_token};
  await verifySession();$("login-password").value="";setConnection(true);await showApp();
 }catch(e){logout(e.message)}finally{$("login-submit").disabled=false}
});
function extractList(data,kind,depth=0){if(Array.isArray(data))return data;if(depth>4||!data||typeof data!=="object")throw new Error("Format daftar dari API tidak dikenali.");const keys=kind==="assets"?["assets","inventory","inventories","items","results","data"]:["loans","loan_requests","loanRequests","borrowings","requests","items","results","data","records","projections"];for(const key of keys){if(data[key]!==undefined){try{return extractList(data[key],kind,depth+1)}catch{}}}const arrays=Object.values(data).filter(Array.isArray);if(arrays.length===1)return arrays[0];throw new Error("API tidak mengembalikan daftar "+kind+" yang dikenali.")}
function first(obj,...keys){for(const k of keys)if(obj?.[k]!==undefined&&obj[k]!==null)return obj[k];return null}
function statusOf(value){const n=String(value||"unknown").toLowerCase().trim().replace(/[ -]/g,"_");return ({handedover:"handed_over",handover:"handed_over",canceled:"cancelled",waiting:"pending",menunggu:"pending",disetujui:"approved",ditolak:"rejected",dibatalkan:"cancelled",diserahkan:"handed_over"})[n]||n}
function normalizedAsset(a){return {...a,id:first(a,"asset_id","id"),code:first(a,"asset_code","code"),name:first(a,"name","asset_name","nama"),total:first(a,"total_stock","stock_total","stock","quantity"),available:first(a,"available_stock","stock_available","available"),category:first(a,"category","kategori"),condition:first(a,"condition","kondisi"),location:first(a,"location","lokasi")}}
function normalizedLoan(l){const raw=l.loan&&typeof l.loan==="object"?{...l,...l.loan}:l;return {...raw,id:first(raw,"loan_id","id","transaction_id"),studentId:first(raw,"student_id","nim")??first(raw.student,"id","student_id","nim"),studentName:first(raw,"student_name","borrower_name","name")??first(raw.student,"name","student_name"),assetId:first(raw,"asset_id")??first(raw.asset,"asset_id","id"),assetName:first(raw,"asset_name")??first(raw.asset,"name","asset_name"),quantity:first(raw,"quantity","amount","qty"),purpose:first(raw,"purpose","reason","description"),status:statusOf(first(raw,"status","loan_status","current_status")),created:first(raw,"created_at","requested_at","occurred_at"),updated:first(raw,"updated_at","processed_at","handed_over_at")}}
async function refresh({quiet=false}={}){
 if(!state.session||state.loading)return;
 state.loading=true;const generation=state.generation;$("refresh").disabled=true;
 try{
   const keys=["assets","loans"];
   const results=await Promise.allSettled(keys.map(async key=>{
      const route=state.routes[key];
      const {data}=await call(route);return extractList(data,key).map(key==="assets"?normalizedAsset:normalizedLoan);
   }));
   if(generation!==state.generation)return;
   const authFailure=results.find(x=>x.status==="rejected"&&x.reason?.status===401);if(authFailure){logout(authFailure.reason.message+". Silakan masuk kembali.");return}
   for(let i=0;i<keys.length;i++){const key=keys[i],result=results[i];if(result.status==="fulfilled"){state[key]=result.value;delete state.errors[key]}else{state.errors[key]=result.reason.message;state[key]=null}}
   const errors=Object.values(state.errors);setConnection(errors.length<2);
   if(errors.length)notice(errors.join("\n"),"error");else {notice("");$("last-sync").textContent="Sinkron "+new Date().toLocaleTimeString("id-ID",{hour:"2-digit",minute:"2-digit",second:"2-digit"})}
   render();
 }finally{if(generation===state.generation){state.loading=false;$("refresh").disabled=false}}
}
function statusBadge(status){return '<span class="status '+(statusNames[status]?status:"unknown")+'">'+escapeHTML(statusNames[status]||status)+'</span>'}
function assetName(l){return l.assetName||state.assets?.find(a=>String(a.id)===String(l.assetId))?.name||("Alat #"+(l.assetId??"–"))}
function formatDate(value){if(!value)return "–";const dt=new Date(value);return Number.isNaN(+dt)?String(value):dt.toLocaleString("id-ID",{dateStyle:"medium",timeStyle:"short"})}
function emptyRow(col,msg){return '<tr><td class="empty" colspan="'+col+'">'+icon("inbox")+escapeHTML(msg)+'</td></tr>'}
function makeAction(key,l,label,style=""){const route=state.routes[key];const disabled=key!=="detail"&&!route||l.id==null;return '<button class="action '+style+'" data-action="'+key+'" data-id="'+escapeHTML(l.id)+'" '+(disabled?'disabled title="Endpoint aksi belum tersedia"':'')+'>'+escapeHTML(label)+'</button>'}
function loanActions(l,compact=false){let s="";if(l.status==="pending")s=makeAction("approve",l,"Setujui")+makeAction("reject",l,"Tolak","reject");if(l.status==="approved")s=makeAction("handover",l,"Serahkan");if(!compact&&["pending","approved"].includes(l.status))s+=makeAction("cancel",l,"Batalkan","reject");if(!compact||!s)s+=makeAction("detail",l,"Detail","details");return '<div class="actions">'+s+'</div>'}
function searchMatch(l,q){return [l.id,l.studentId,l.studentName,l.purpose,l.status,statusNames[l.status],assetName(l)].some(x=>String(x??"").toLowerCase().includes(q.toLowerCase().trim()))}
function render(){
 const loans=state.loans, assets=state.assets;
 for(const [id,status] of [["stat-pending","pending"],["stat-approved","approved"],["stat-handed","handed_over"]])$(id).textContent=loans?loans.filter(l=>l.status===status).length:"–";
 $("stat-assets").textContent=assets?assets.length:"–";
 const pending=loans?.filter(l=>l.status==="pending").length||0;$("nav-count").hidden=!pending;$("nav-count").textContent=pending;
 const urgent=loans?.filter(l=>["pending","approved"].includes(l.status)).slice().sort((a,b)=>(a.status==="pending"?0:1)-(b.status==="pending"?0:1)).slice(0,6);
 $("dashboard-loans").innerHTML=urgent?.length?urgent.map(l=>'<tr><td><strong>'+escapeHTML(l.studentName||l.studentId||"Mahasiswa")+'</strong><small>'+escapeHTML(assetName(l))+' · '+escapeHTML(l.quantity)+' unit</small></td><td>'+statusBadge(l.status)+'</td><td>'+loanActions(l,true)+'</td></tr>').join(""):emptyRow(3,loans?"Tidak ada pengajuan yang perlu diproses":state.errors.loans?"Data pengajuan tidak tersedia":"Memuat pengajuan...");
 $("stock-list").innerHTML=assets?.length?assets.slice().sort((a,b)=>(a.available??Infinity)-(b.available??Infinity)).slice(0,5).map(a=>{const total=Number(a.total),count=Number(a.available),pct=total>0&&a.available!==null?Math.max(0,Math.min(100,count/total*100)):0;return '<div class="stock-item"><div class="stock-heading"><strong>'+escapeHTML(a.name)+'</strong><span class="stock-count">'+escapeHTML(a.available)+' / '+escapeHTML(a.total)+'</span></div><div class="bar '+(pct<=25?"low":"")+'"><span style="width:'+pct+'%"></span></div></div>'}).join(""):'<div class="empty">'+icon("box")+escapeHTML(assets?"Belum ada inventaris":state.errors.assets?"Data inventaris tidak tersedia":"Memuat inventaris...")+'</div>';
 renderLoans();renderInventory();
}
function renderLoans(){for(const page of ["loans","history"]){
 const historical=page==="history",filter=historical?state.historyFilter:state.loanFilter,q=$(historical?"history-search":"loan-search").value;
 const baseList=state.loans?.filter(l=>historical?!["pending","approved"].includes(l.status):["pending","approved"].includes(l.status))||[];
 const filtered=baseList.filter(l=>(filter==="all"||l.status===filter)&&searchMatch(l,q)).sort((a,b)=>String(b.created||b.id).localeCompare(String(a.created||a.id),undefined,{numeric:true}));
 $(page+"-body").innerHTML=filtered.length?filtered.map(l=>'<tr><td><strong>#'+escapeHTML(l.id)+'</strong><small>'+escapeHTML(formatDate(l.created))+'</small></td><td><strong>'+escapeHTML(l.studentName||l.studentId||"–")+'</strong><small>'+escapeHTML(l.studentId)+'</small></td><td><strong>'+escapeHTML(assetName(l))+'</strong><small>'+escapeHTML(l.quantity)+' unit</small></td><td>'+escapeHTML(l.purpose)+'</td><td>'+statusBadge(l.status)+'</td><td>'+loanActions(l)+'</td></tr>').join(""):emptyRow(6,state.loans?"Tidak ada transaksi yang sesuai":state.errors.loans?"Data tidak tersedia":"Memuat transaksi...");
 $(page+"-count").textContent=state.loans?filtered.length+" dari "+baseList.length+" transaksi":"";
}}
function renderInventory(){const q=$("asset-search").value.trim().toLowerCase();const assets=state.assets?.filter(a=>[a.name,a.code,a.category,a.location].some(v=>String(v??"").toLowerCase().includes(q)))||[];
 $("inventory-body").innerHTML=assets.length?assets.map(a=>'<tr><td><strong>'+escapeHTML(a.name)+'</strong><small>'+escapeHTML(a.code||("ID "+a.id))+'</small></td><td>'+escapeHTML(a.category)+'</td><td><strong>'+escapeHTML(a.available)+' / '+escapeHTML(a.total)+'</strong><small>'+((a.available!=null&&Number(a.available)===0)?"Stok habis":"Unit tersedia")+'</small></td><td>'+escapeHTML(a.condition)+'</td><td>'+escapeHTML(a.location)+'</td></tr>').join(""):emptyRow(5,state.assets?"Tidak ada inventaris yang sesuai":state.errors.assets?"Data tidak tersedia":"Memuat inventaris...");
 $("inventory-count").textContent=state.assets?assets.length+" dari "+state.assets.length+" alat":"";
 $("add-asset").disabled=!state.routes.add;
}
const pages={dashboard:"Ringkasan",loans:"Pengajuan",inventory:"Inventaris",history:"Riwayat"};
function go(page){if(!pages[page])return;state.page=page;document.querySelectorAll(".page").forEach(e=>e.hidden=e.id!=="page-"+page);document.querySelectorAll(".nav[data-page]").forEach(e=>e.classList.toggle("active",e.dataset.page===page));$("breadcrumb").textContent=pages[page];document.querySelector(".sidebar").classList.remove("open");render()}
document.addEventListener("click",e=>{const b=e.target.closest("button");if(!b)return;if(b.dataset.page||b.dataset.go)go(b.dataset.page||b.dataset.go);if(b.dataset.action){const loan=state.loans?.find(l=>String(l.id)===b.dataset.id);if(loan)openLoan(loan,b.dataset.action)}});
for(const key of ["loan","history"]){$(key+"-tabs").addEventListener("click",e=>{const b=e.target.closest("[data-filter]");if(!b)return;state[key+"Filter"]=b.dataset.filter;$(key+"-tabs").querySelectorAll("button").forEach(x=>x.classList.toggle("selected",x===b));renderLoans()});$(key+"-search").addEventListener("input",renderLoans)}
$("asset-search").addEventListener("input",renderInventory);
$("refresh").addEventListener("click",()=>refresh());$("logout").addEventListener("click",serverLogout);$("dismiss-toast").addEventListener("click",()=>$("toast").hidden=true);$("menu-toggle").addEventListener("click",()=>document.querySelector(".sidebar").classList.toggle("open"));
let modalHandler=null;
function openModal({title,description="",content="",submit="Simpan",danger=false,onSubmit=null}){
 $("modal-title").textContent=title;$("modal-description").textContent=description;$("modal-content").innerHTML=content;$("modal-error").hidden=true;$("modal-submit").hidden=!onSubmit;$("modal-submit").className="primary"+(danger?" danger-button":"");$("modal-submit").textContent=submit;$("modal-cancel").textContent=onSubmit?"Batal":"Tutup";modalHandler=onSubmit;$("modal").showModal();
}
function closeModal(){if(!state.actionBusy)$("modal").close()}$("modal-close").addEventListener("click",closeModal);$("modal-cancel").addEventListener("click",closeModal);$("modal").addEventListener("cancel",e=>{if(state.actionBusy)e.preventDefault()});
$("modal-form").addEventListener("submit",async e=>{
 e.preventDefault();if(!modalHandler||state.actionBusy)return;state.actionBusy=true;$("modal-submit").disabled=true;$("modal-error").hidden=true;
 try{await modalHandler(new FormData(e.currentTarget));$("modal").close()}catch(err){if(err.status===401){logout(err.message+". Silakan masuk kembali.");return}$("modal-error").textContent=err.message;$("modal-error").hidden=false}
 finally{state.actionBusy=false;$("modal-submit").disabled=false}
});
function detailHTML(l){const fields=[["ID peminjaman","#"+l.id],["Mahasiswa",l.studentName],["NIM",l.studentId],["Alat",assetName(l)],["Jumlah",l.quantity],["Pengajuan",formatDate(l.created)],["Keperluan",l.purpose],["Diperbarui",formatDate(l.updated)]];return '<div class="detail-list">'+fields.map(([k,v])=>'<div><small>'+escapeHTML(k)+'</small><strong>'+escapeHTML(v)+'</strong></div>').join("")+'<div><small>Status</small>'+statusBadge(l.status)+'</div></div>'}
const actionMeta={approve:["Setujui peminjaman","Pastikan stok tersedia sebelum menyetujui.","Setujui","Permintaan persetujuan dikirim."],reject:["Tolak peminjaman","Pengajuan akan ditolak melalui API App B.","Tolak","Permintaan penolakan dikirim."],handover:["Serahkan alat","Pastikan alat benar-benar sudah diserahkan kepada mahasiswa.","Konfirmasi penyerahan","Permintaan penyerahan dikirim."],cancel:["Batalkan peminjaman","Konfirmasi pembatalan sesuai aturan transaksi pada backend.","Batalkan peminjaman","Permintaan pembatalan dikirim."]};
function typeValue(schema){const s=schemaOf(schema);return s.type||"string"}
function formFields(schema,defaults={},exclude=[]){
 let html="";
 for(const [key,raw] of Object.entries(schema.properties||{})){
   if(exclude.includes(key)||raw.readOnly)continue;const s=schemaOf(raw),type=typeValue(raw),required=schema.required?.includes(key),value=defaults[key]??s.default??"",label=({asset_code:"Kode alat",name:"Nama alat",category:"Kategori",total_stock:"Total stok",available_stock:"Stok tersedia",condition:"Kondisi",location:"Lokasi",reason:"Alasan",notes:"Catatan",rejection_reason:"Alasan penolakan",remark:"Catatan"})[key]||s.title||key.replaceAll("_"," ");
   let field;
   const attrs='name="'+escapeHTML(key)+'" '+(required?"required ":"");
   if(s.enum){field='<select '+attrs+'><option value="">Pilih...</option>'+s.enum.map(x=>'<option value="'+escapeHTML(x)+'" '+(String(x)===String(value)?"selected":"")+'>'+escapeHTML(x)+'</option>').join("")+'</select>'}
   else if(type==="boolean"){field='<select '+attrs+'><option value="true">Ya</option><option value="false" '+(value===false?"selected":"")+'>Tidak</option></select>'}
   else if(type==="number"||type==="integer"){field='<input type="number" step="'+(type==="integer"?"1":"any")+'" '+attrs+(s.minimum!==undefined?'min="'+s.minimum+'" ':'')+(s.maximum!==undefined?'max="'+s.maximum+'" ':'')+'value="'+escapeHTML(value)+'">'}
   else if(type==="string"){field='<input '+attrs+'value="'+escapeHTML(value)+'" '+(s.minLength?'minlength="'+s.minLength+'" ':'' )+(s.maxLength?'maxlength="'+s.maxLength+'" ':'')+'>'}
   else{field='<textarea '+attrs+' placeholder="JSON">'+escapeHTML(value)+'</textarea>'}
   html+='<div class="field"><label>'+escapeHTML(label)+(required?" *":"")+'</label>'+field+'</div>';
 }
 return html?'<div class="fields">'+html+'</div>':"";
}
function serialize(form,schema,defaults={}){
 const out={...defaults};
 for(const [k,v] of form.entries()){
   const raw=schema.properties?.[k]||{},s=schemaOf(raw),type=typeValue(raw);
   if(v===""&&!schema.required?.includes(k))continue;
   if(type==="number"||type==="integer")out[k]=Number(v);else if(type==="boolean")out[k]=v==="true";else if(["object","array"].includes(type))out[k]=JSON.parse(v);else out[k]=v;
 }
 return out;
}
function openLoan(l,key){
 if(key==="detail"){openModal({title:"Detail peminjaman",content:detailHTML(l)});return}
 const route=routes[key],meta=actionMeta[key];
 if(!route||!meta)return;
 if(!(["approve","reject"].includes(key)&&l.status==="pending"||key==="handover"&&l.status==="approved"||key==="cancel"&&["pending","approved"].includes(l.status)))return;
 openModal({title:meta[0],description:meta[1],content:detailHTML(l),submit:meta[2],danger:["reject","cancel"].includes(key),onSubmit:async()=>{
  const {data}=await call(route,{id:l.id,body:{action:key}});
  toast((data?.message||meta[3])+" · "+(statusNames[data?.status]||data?.status||"Data diperbarui")+"." );
  await refresh();setTimeout(()=>refresh({quiet:true}),1700);
 }});
}
$("add-asset").addEventListener("click",()=>{
 const route=state.routes.add;if(!route)return;
 const schema=ASSET_SCHEMA;
 const omit=["id","asset_id","created_at","updated_at"];openModal({title:"Tambah inventaris",description:"Masukkan informasi alat baru yang tersedia di laboratorium.",content:formFields(schema,{},omit),submit:"Simpan inventaris",onSubmit:async form=>{
  const body=serialize(form,schema);if(!body.asset_code?.trim()||!body.name?.trim())throw new Error("Kode dan nama alat wajib diisi.");if(!Number.isInteger(body.total_stock)||!Number.isInteger(body.available_stock)||body.total_stock<0||body.available_stock<0)throw new Error("Stok harus berupa bilangan bulat tidak negatif.");if(body.available_stock>body.total_stock)throw new Error("Stok tersedia tidak boleh melebihi total stok.");
  const {data}=await call(route,{body});if(data?.success===false||data?.ok===false)throw new Error(data.message||"Penyimpanan gagal.");toast("Inventaris berhasil disimpan melalui API App B.");await refresh();
 }});
});
(async()=>{
 // Hapus token frontend versi lama agar pengguna login dengan sesi baru.
 sessionStorage.removeItem("labdesk.operator");
 try{
   await requestUrl(base+"/");setConnection(true);
   let saved;try{saved=JSON.parse(sessionStorage.getItem(SESSION_KEY)||"null")}catch{}
   if(saved?.id&&typeof saved.token==="string"&&saved.token){
     state.session=saved;
     try{await verifySession();await showApp()}catch(e){logout(e.message+". Silakan masuk kembali.")}
   }
 }catch(e){setConnection(false);loginError(e.message)}
})();
setInterval(()=>{if(state.session&&!document.hidden&&!state.actionBusy)refresh({quiet:true})},12000);

// =====================================
// KONTROL WORKER RABBITMQ
// =====================================

let workerBusy = false;

const workerGetRoute = {
    method: "GET",
    path: "/operator/worker"
};

const workerUpdateRoute = {
    method: "PUT",
    path: "/operator/worker"
};


function updateWorkerDisplay(enabled) {

    const status = $("worker-status");
    const description = $("worker-description");

    if (enabled) {

        status.textContent = "ON";
        status.className = "worker-badge online";

        description.textContent =
            "Pemrosesan pengajuan diaktifkan.";

        $("worker-on").disabled = true;
        $("worker-off").disabled = false;

    } else {

        status.textContent = "OFF";
        status.className = "worker-badge offline";

        description.textContent =
            "Pemrosesan pengajuan dijeda.";

        $("worker-on").disabled = false;
        $("worker-off").disabled = true;

    }
}


async function refreshWorker() {

    if (!state.session || workerBusy) {
        return;
    }

    const generation = state.generation;
    workerBusy = true;

    try {

        const { data } = await call(workerGetRoute);

        if (generation !== state.generation) {
            return;
        }

        if (typeof data?.enabled !== "boolean") {
            throw new Error("Status worker tidak valid.");
        }

        updateWorkerDisplay(data.enabled);

    } catch (error) {

        if (generation !== state.generation) {
            return;
        }

        if (error.status === 401) {
            logout("Sesi berakhir. Silakan login kembali.");
            return;
        }

        $("worker-status").textContent = "Tidak diketahui";

        $("worker-status").className =
            "worker-badge";

        $("worker-description").textContent =
            "Status worker tidak dapat diperoleh.";

        $("worker-on").disabled = true;
        $("worker-off").disabled = true;

    } finally {

        workerBusy = false;

    }
}


async function changeWorkerStatus(enabled) {

    if (!state.session || workerBusy) {
        return;
    }

    const generation = state.generation;
    workerBusy = true;

    $("worker-on").disabled = true;
    $("worker-off").disabled = true;

    try {

        const { data } = await call(
            workerUpdateRoute,
            {
                body: {
                    enabled: enabled
                }
            }
        );

        if (generation !== state.generation) {
            return;
        }

        if (typeof data?.enabled !== "boolean") {
            throw new Error("Status worker tidak valid.");
        }

        updateWorkerDisplay(data.enabled);

        toast(
            data.enabled
                ? "Pemrosesan worker diaktifkan."
                : "Pemrosesan worker dijeda."
        );

        await refresh();

    } catch (error) {

        if (generation !== state.generation) {
            return;
        }

        if (error.status === 401) {
            logout("Sesi berakhir. Silakan login kembali.");
            return;
        }

        toast(
            "Gagal mengubah status worker: " +
            error.message
        );

    } finally {

        workerBusy = false;

        if (
            state.session &&
            generation === state.generation
        ) {
            await refreshWorker();
        }

    }
}


$("worker-on").addEventListener("click", () => {

    changeWorkerStatus(true);

});


$("worker-off").addEventListener("click", () => {

    changeWorkerStatus(false);

});


setInterval(() => {

    if (state.session && !document.hidden) {

        refreshWorker();

    }

}, 4000);