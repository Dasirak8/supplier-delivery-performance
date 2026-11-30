'use strict';
const data = JSON.parse(document.getElementById('study-data').textContent);
const el = id => document.getElementById(id);
const num = new Intl.NumberFormat('en-US');
const n = v => num.format(v);
const d = v => v.toFixed(1);
const rate = (late,orders) => orders ? late/orders : 0;
const pct = v => `${(100*v).toFixed(1)}%`;
const keys = ['orders','late','severe','late_days','delivery_days','promise_days'];
const months = [...new Set(data.routes.map(row => row.month))].sort();
function node(tag,text,className) {
  const a = document.createElement(tag);
  if (text !== undefined) a.textContent=text;
  if (className) a.className=className;
  return a;
}
function options(id, rows, key, label) {
  const a = el(id);
  a.add(new Option(label,''));
  for (const value of [...new Set(rows.map(r => r[key]))].sort()) a.add(new Option(value,value));
}
function group(rows,key) {
  const groups = new Map();
  for (const row of rows) {
    const id = key(row);
    if (!groups.has(id)) groups.set(id, Object.fromEntries(keys.map(k => [k,0])));
    const s = groups.get(id);
    for (const k of keys) s[k] += row[k];
  }
  return groups;
}
function table(id,headers,rows,empty) {
  const wrap = el(id);
  wrap.replaceChildren();
  if (!rows.length) { wrap.append(node('p',empty,'empty')); return; }
  const t=node('table'), h=t.createTHead().insertRow(), body=t.createTBody();
  for (const name of headers) {
    const th=node('th',name); th.scope='col'; h.append(th);
  }
  for (const row of rows) {
    const tr=body.insertRow();
    row.forEach((val,i) => {
      if (!i) { const th=node('th',val); th.scope='row'; tr.append(th); }
      else tr.insertCell().textContent=val;
    });
  }
  wrap.append(t);
}
function stat(name,value,note) {
  const box=node('div',undefined,'stat');
  box.append(node('span',name),node('strong',value),node('small',note));
  return box;
}
function svg(tag, attrs, text) {
  const a=document.createElementNS('http://www.w3.org/2000/svg',tag);
  for (const [k,v] of Object.entries(attrs)) a.setAttribute(k,v);
  if (text !== undefined) a.textContent=text;
  return a;
}
function plot(rows) {
  const target=el('trend');
  const grouped=group(rows,r=>r.month);
  const sample=el('month').value ? [el('month').value] : months;
  target.replaceChildren();
  table('monthly',['Purchase month','Orders','Late orders','Late rate','Avg. actual days','Avg. estimated days'],
    sample.flatMap(m => {const v=grouped.get(m);return v?[[m,n(v.orders),n(v.late),pct(rate(v.late,v.orders)),d(v.delivery_days/v.orders),d(v.promise_days/v.orders)]]:[];}),
    'No monthly values for this selection.');
  if (!grouped.size) {target.append(node('p','No orders for these filters.','empty'));return;}
  const high=Math.max(...[...grouped.values()].map(v=>rate(v.late,v.orders)));
  const upper=Math.max(.2,Math.ceil(high*5)/5);
  const chart=svg('svg',{class:'chart',viewBox:'0 0 660 235',role:'img','aria-label':'Monthly late rate chart. Exact values are available in Monthly values.'});
  for (let i=0;i<=4;i++) {
    const y=187-i*42;
    chart.append(svg('line',{x1:55,x2:636,y1:y,y2:y,class:'grid'}),svg('text',{x:47,y:y+4,'text-anchor':'end'},`${Math.round(upper*i*25)}%`));
  }
  let pen=false, path='';
  const dots=[];
  sample.forEach((month,i) => {
    const v=grouped.get(month), x=sample.length===1?345:55+581*i/(sample.length-1);
    if (sample.length<=2 || i%3===0 || i===sample.length-1) {
      chart.append(svg('text',{x,y:213,'text-anchor':'middle'},month.slice(2)));
    }
    if (!v) {pen=false;return;}
    const r=rate(v.late,v.orders), y=187-168*r/upper;
    path+=`${pen?'L':'M'}${x} ${y} `;pen=true;
    const point=svg('circle',{cx:x,cy:y,r:r===high?5:3.5,class:r===high?'peak':'dot'});
    point.append(svg('title',{},`${month}: ${pct(r)} late (${n(v.late)} of ${n(v.orders)})`));
    dots.push(point);
  });
  chart.append(svg('path',{d:path,class:'plot'}),...dots);
  target.append(chart);
}
function geography(rows) {
  const wrap=el('geography');wrap.replaceChildren();
  const groups=group(rows,r=>r.origin===r.destination);
  for (const same of [true,false]) {
    const v=groups.get(same), card=node('div',undefined,'geo-row');
    const label=node('div',same?'Same state':'Cross state');
    label.append(node('strong',v?pct(rate(v.late,v.orders)):'—'));
    const bar=node('div',undefined,`bar${same?'':' cross'}`), fill=node('span');
    bar.setAttribute('aria-hidden','true');
    fill.style.width=pct(v?rate(v.late,v.orders):0);
    bar.append(fill);
    card.append(label,bar,node('small',v?`${n(v.late)} late / ${n(v.orders)} orders · ${d(v.delivery_days/v.orders)} days avg. delivery`:'No eligible orders'));
    wrap.append(card);
  }
}
function routes(rows) {
  const grouped=group(rows,r=>`${r.origin} → ${r.destination}`);
  const ranking=[...grouped].filter(([,v])=>v.orders>=Number(el('route-min').value));
  const by=el('route-sort').value==='rate' ? v=>rate(v.late,v.orders) : v=>v.late;
  ranking.sort((a,b)=>by(b[1])-by(a[1]) || b[1].orders-a[1].orders || a[0].localeCompare(b[0]));
  table('routes',['Route','Orders','Late orders','Late rate','7+ days late','Avg. delivery days'],ranking.slice(0,12).map(([key,v])=>[key,n(v.orders),n(v.late),pct(rate(v.late,v.orders)),n(v.severe),d(v.delivery_days/v.orders)]),'No routes meet the filters and minimum order count.');
}
function sellers() {
  const state=el('seller-state').value;
  const ranked=data.sellers.filter(r=>!state || r.origin===state);
  const excess=r=>r.comparable_late-r.expected_late;
  ranked.sort((a,b)=>excess(b)-excess(a) || b.comparable_orders-a.comparable_orders || a.seller.localeCompare(b.seller));
  table('sellers',['Seller','State','Eligible orders','Comparable orders','Observed late','Expected late','Excess late'],ranked.slice(0,12).map(r=>[r.seller,r.origin,n(r.orders),n(r.comparable_orders),n(r.comparable_late),d(r.expected_late),d(excess(r))]),'No sellers meet the coverage threshold in this state.');
}
function refresh() {
  const [month,origin,destination]=['month','origin','destination'].map(k=>el(k).value);
  const filtered=data.routes.filter(r=>(!month||r.month===month)&&(!origin||r.origin===origin)&&(!destination||r.destination===destination));
  const v=group(filtered,()=>0).get(0), orders=v?.orders||0;
  el('selection').textContent=`${n(orders)} eligible orders match · ${month||'All purchase months'} · ${origin||'All seller states'} → ${destination||'All customer states'}`;
  el('stats').replaceChildren(
    stat('Eligible orders',n(orders),'Delivered, single seller'),
    stat('On time',v?pct(1-rate(v.late,orders)):'—',v?`${n(orders-v.late)} at or before promise date`:'No eligible orders'),
    stat('7+ days late',v?pct(rate(v.severe,orders)):'—',v?`${n(v.severe)} orders overdue by a week or more`:'No eligible orders'),
    stat('Avg. delivery time',v?`${d(v.delivery_days/orders)} days`:'—',v?`${d(v.promise_days/orders)} days avg. estimated`:'No eligible orders'));
  plot(filtered);geography(filtered);routes(filtered);
}
function switchView(name) {
  for (const id of ['overview','diagnostics']) {
    const active=id===name;
    el(id).hidden=!active;
    el(`${id}-tab`).setAttribute('aria-pressed',String(active));
  }
}
function addAudit() {
  const labels={outside_window:'Purchase outside the study window',not_delivered:'Status not delivered',missing_date:'Missing delivery or estimated date',missing_purchase:'Missing purchase date',chronology:'Invalid date sequence',immature_promise:'Promise after follow-up eligibility cutoff',after_snapshot:'Delivery recorded after snapshot cutoff',no_items:'No order item records',multi_seller:'More than one seller',eligible:'Eligible delivered orders'};
  const elements=[['Raw order records',data.audit.raw_counts.orders],...Object.entries(data.audit.order_dispositions).map(([k,v])=>[labels[k]||k,v])];
  for (const [k,v] of elements) el('audit').append(node('dt',k),node('dd',n(v)));
}
options('month',data.routes,'month','All months');
options('origin',data.routes,'origin','All seller states');
options('destination',data.routes,'destination','All customer states');
options('seller-state',data.sellers,'origin','All seller states');
for (const id of ['month','origin','destination','route-sort','route-min']) el(id).addEventListener('change',refresh);
el('seller-state').addEventListener('change',sellers);
el('reset').addEventListener('click',()=>{ for (const id of ['month','origin','destination']) el(id).value='';refresh(); });
for (const id of ['overview','diagnostics']) el(`${id}-tab`).addEventListener('click',()=>switchView(id));
addAudit();refresh();sellers();
