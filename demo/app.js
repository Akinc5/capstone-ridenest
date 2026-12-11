const $=id=>document.getElementById(id);
let scenarios=[], token=null, current=null, busy=false, spoken=0;
const phaseNames={verify:"01 Verify",intent:"02 Classify",ride:"03 Lookup",confirm:"04 Confirm",recovered:"05 Recover",done:"06 Resolve"};
function node(tag,text,cls){const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e}
function chosen(){return scenarios.find(x=>x.id===$('scenario').value)||{}}
async function api(path,data){const r=await fetch(path,data?{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)}:{});const j=await r.json();if(!r.ok)throw Error(j.error||"Request failed");return j}
function btn(label,action,fields={},secondary=false){const b=node("button",label,secondary?"secondary":"");b.onclick=()=>act(action,fields);b.disabled=busy;return b}
function field(label,id,value){const l=node("label",label);const i=node("input");i.id=id;i.value=value;i.autocomplete="off";i.maxLength=100;l.append(i);return l}
function render(){
 if(!current)return;
 $('flow').replaceChildren(...Object.entries(phaseNames).map(([k,v])=>node("span",v,k===current.phase?"active":"")));
 $('chat').replaceChildren(...current.chat.map(m=>{const d=node("div",undefined,"chat "+m.role);d.append(node("small",m.role),node("div",m.text));return d}));$('chat').scrollTop=$('chat').scrollHeight;
 const s=current.state;const entries=[["Verified",s.verified?"YES":"NO"],["Rider",s.rider_id||"—"],["Intent",s.intent_tag||"—"],["Ride",s.ride_id||"—"],["Fleet",s.fleet||"—"],["Age (hours)",s.ride_id?String(s.ride_age_hours):"—"],["Verification retries",String(s.verification_attempts)],["Intent retries",String(s.intent_attempts)]];
 $('state').replaceChildren(...entries.map(([k,v])=>{const d=node("div");d.append(node("small",k),node("b",v));return d}));
 const controls=$('controls');controls.replaceChildren();const c=chosen();
 if(current.phase==="verify"){controls.append(field("Fictional rider ID","rid",c.rider||"RN4001"),field("Fictional date of birth","dob",c.dob||"2000-04-12"),field("Fictional last four phone digits","last4",c.last4||"4101"));const b=node("button","Verify caller");b.disabled=busy;b.onclick=()=>act("verify",{rider_id:$('rid').value,dob:$('dob').value,last4:$('last4').value});controls.append(b)}
 if(current.phase==="intent"){for(const i of ["fare","lost item","complaint","unclear"])controls.append(btn(i===c.intent||(!c.intent&&i==="fare")?i+" · suggested":i,"intent",{intent:i},i!==(c.intent||"fare")))}
 if(current.phase==="ride"){controls.append(field("Ride ID","ride",c.ride||"R401"));const b=node("button","Look up ride");b.disabled=busy;b.onclick=()=>act("ride",{ride_id:$('ride').value});controls.append(b)}
 if(current.phase==="confirm")controls.append(btn("Yes, correct","confirm",{yes:true}),btn("No, retry","confirm",{yes:false},true));
 if(current.phase==="recovered")controls.append(btn("Not recovered","recovered",{yes:false}),btn("Recovered","recovered",{yes:true},true));
 if(current.phase==="done")controls.append(node("strong","Call complete. Start a new scenario to continue."));
 const trace=$('trace');trace.replaceChildren();for(const [i,t] of current.trace.entries()){const d=node("details");d.open=i===current.trace.length-1;d.append(node("summary",(i+1)+". "+t.tool+" · "+(t.result.status||"")),node("pre",JSON.stringify({input:t.args,output:t.result},null,2)));trace.append(d)}
 const out=$('outcome');out.replaceChildren();if(current.quote||current.handoff){const d=node("div",undefined,"outcome");const q=current.quote;if(q){let amount=q.credit_quote_rupees??q.lost_item_pickup_fee_rupees;if(amount!==undefined&&amount!==null)d.append(node("b","₹"+amount+" · demo quote"));d.append(node("p",q.status))}if(current.handoff)d.append(node("strong","Handoff: "+current.handoff.destination),node("p",current.handoff.reason||""));out.append(d)}
 document.querySelectorAll(".safety button").forEach(b=>b.disabled=busy||current.phase==="done");
 if($('voice').checked&&"speechSynthesis" in window){for(const m of current.chat.slice(spoken)){if(m.role==="agent"){const u=new SpeechSynthesisUtterance(m.text);u.lang="en-IN";speechSynthesis.speak(u)}}}spoken=current.chat.length;
}
async function act(action,fields={}){if(busy||!token)return;busy=true;$('error').textContent="";document.querySelectorAll("button").forEach(b=>b.disabled=true);try{current=await api("/api/action",{session:token,action,...fields})}catch(e){$('error').textContent=e.message}finally{busy=false;$('start').disabled=false;render()}}
async function start(){if(busy)return;busy=true;$('start').disabled=true;$('error').textContent="";if("speechSynthesis" in window)speechSynthesis.cancel();try{const r=await api("/api/start",{});token=r.session;current=r;spoken=0}catch(e){$('error').textContent=e.message}finally{busy=false;$('start').disabled=false;render()}}
$('start').onclick=start;$('scenario').onchange=start;$('voice').onchange=()=>{if(!$('voice').checked&&"speechSynthesis" in window)speechSynthesis.cancel()};document.querySelectorAll("[data-action]").forEach(b=>b.onclick=()=>act(b.dataset.action));
(async()=>{try{scenarios=await api("/api/scenarios");for(const s of scenarios){const o=node("option",s.label);o.value=s.id;$('scenario').append(o)}await start()}catch(e){$('error').textContent=e.message}})();
