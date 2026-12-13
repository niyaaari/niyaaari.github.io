import { useEffect, useMemo, useState } from "react";
import { GlassCard } from "./components/liquid-glass/glass-card";

type Timer = { id: string; name: string; duration: number; remaining: number; running: boolean; endAt: number | null };
const STORE = "kubearma-clock2-timers-v1";
const pad = (n: number) => String(n).padStart(2, "0");
const clockText = (s: number) => `${pad(Math.floor(s / 3600))}:${pad(Math.floor(s / 60) % 60)}:${pad(s % 60)}`;
const loadTimers = (): Timer[] => { try { return JSON.parse(localStorage.getItem(STORE) || "[]"); } catch { return []; } };
export default function App() {
 const [now, setNow] = useState(Date.now());
 const [timers, setTimers] = useState<Timer[]>(loadTimers);
 const [name, setName] = useState("");
 const [minutes, setMinutes] = useState("5");
 const [seconds, setSeconds] = useState("00");
 const [tab, setTab] = useState<"clock"|"timer">("clock");
 const [format, setFormat] = useState<"24"|"12">("24");
 const [showSeconds, setShowSeconds] = useState(true);
 useEffect(() => { const id = window.setInterval(() => setNow(Date.now()), 200); return () => clearInterval(id); }, []);
 useEffect(() => { localStorage.setItem(STORE, JSON.stringify(timers)); }, [timers]);
 const date = useMemo(() => new Intl.DateTimeFormat("ja-JP",{year:"numeric",month:"long",day:"numeric",weekday:"long"}).format(now),[now]);
 const time = useMemo(() => new Intl.DateTimeFormat("ja-JP",{hour:"2-digit",minute:"2-digit",...(showSeconds?{second:"2-digit"}:{}),hour12:format==="12"}).format(now),[now,format,showSeconds]);
 useEffect(() => {
  setTimers(old => old.map(t => t.running && t.endAt ? {...t, remaining: Math.max(0,Math.ceil((t.endAt-now)/1000)), running: now<t.endAt} : t));
 },[now]);
 const addTimer = () => { const total = Math.max(1,Math.min(359999,Number(minutes||0)*60+Number(seconds||0))); const t:Timer={id:crypto.randomUUID(),name:name.trim()||"タイマー",duration:total,remaining:total,running:false,endAt:null}; setTimers(old=>[...old,t]); setName(""); };
 const toggle = (id:string) => setTimers(old=>old.map(t=>t.id!==id?t:t.running?{...t,remaining:Math.max(0,Math.ceil(((t.endAt||now)-now)/1000)),running:false,endAt:null}:{...t,running:true,endAt:now+t.remaining*1000}));
 const reset = (id:string) => setTimers(old=>old.map(t=>t.id===id?{...t,remaining:t.duration,running:false,endAt:null}:t));
 const remove = (id:string) => setTimers(old=>old.filter(t=>t.id!==id));
 return <main className="page">
  <header className="top"><a className="brand" href="https://niyaaari.github.io/">✳ kubearma</a><span className="eyebrow">TIME & COUNTDOWN</span></header>
  <section className="hero">
   <div className="hero-copy"><p className="eyebrow">YOUR PERSONAL TIMEPIECE</p><h1>時計くん<span>2</span></h1><p className="sub">時間を、心地よく。</p></div>
   <GlassCard className="clock-glass" blur={5} tint={0.16}>
    <div className="date">{date}</div><div className="time" aria-live="off">{time}</div><div className="clock-caption">JAPAN STANDARD TIME · UTC+9</div>
   </GlassCard>
  </section>
  <nav className="tabs" aria-label="表示切替"><button className={tab==="clock"?"active":""} onClick={()=>setTab("clock")}>時計</button><button className={tab==="timer"?"active":""} onClick={()=>setTab("timer")}>カウントダウン</button></nav>
  {tab==="clock" ? <section className="settings-panel">
   <div><h2>時計の表示</h2><p>表示スタイルをカスタマイズ</p></div>
   <div className="setting-row"><span>時刻の形式</span><div className="choice"><button className={format==="24"?"selected":""} onClick={()=>setFormat("24")}>24時間</button><button className={format==="12"?"selected":""} onClick={()=>setFormat("12")}>12時間</button></div></div>
   <div className="setting-row"><span>秒を表示</span><button className={showSeconds?"switch on":"switch"} onClick={()=>setShowSeconds(v=>!v)} aria-pressed={showSeconds}><i/></button></div>
  </section> : <section className="timer-section">
   <div className="section-heading"><div><h2>カウントダウン</h2><p>好きな時間を、好きな名前で保存。</p></div><span className="count">{timers.length} ITEMS</span></div>
   <GlassCard className="add-card" blur={4} tint={0.12}>
    <label className="field"><span>タイマー名</span><input value={name} onChange={e=>setName(e.target.value)} placeholder="例：休憩・勉強・料理"/></label>
    <div className="duration-fields"><label className="field"><span>分</span><input type="number" min="0" max="5999" value={minutes} onChange={e=>setMinutes(e.target.value)}/></label><b>:</b><label className="field"><span>秒</span><input type="number" min="0" max="59" value={seconds} onChange={e=>setSeconds(e.target.value)}/></label></div>
    <button className="add-button" onClick={addTimer}>＋ タイマーを追加</button>
   </GlassCard>
   {timers.length===0 ? <div className="empty"><span>◷</span><p>タイマーはまだありません</p><small>上のフォームから追加できます。</small></div> : <div className="timer-list">{timers.map(t=><GlassCard key={t.id} className="timer-card" blur={4} tint={0.1}>
    <div className="timer-info"><strong>{t.name}</strong><small>{t.running?"COUNTING DOWN":t.remaining===0?"FINISHED":"PAUSED"}</small></div><div className={t.remaining===0?"timer-value finished":"timer-value"}>{clockText(t.remaining)}</div>
    <div className="timer-actions"><button className="primary-action" onClick={()=>toggle(t.id)} disabled={t.remaining===0}>{t.running?"一時停止":"スタート"}</button><button onClick={()=>reset(t.id)}>リセット</button><button className="delete" onClick={()=>remove(t.id)} aria-label={t.name+"を削除"}>削除</button></div>
   </GlassCard>)}</div>}
  </section>}
  <footer><span>kubearma · 便利ツールくん</span><span>v26.31</span></footer>
 </main>;
}
