import React, { useState, useEffect, useRef } from 'react';
import { Sparkles, Send, Bookmark, BookmarkCheck, ArrowRight, X, Loader2, TrendingUp, ShoppingBag, Palette, MessageCircle, Heart, ChevronDown } from 'lucide-react';

const AESTHETICS = ['Old Money', 'Streetwear', 'Coquette', 'Clean Girl', 'Korean', 'Y2K', 'Indo-Western', 'Minimalist', 'Boho', 'Editorial'];
const OCCASIONS = ['College Farewell', 'Wedding Guest', 'Date Night', 'Office', 'Brunch', 'Festival', 'Vacation', 'Party', 'Casual Day Out', 'Interview'];
const BODY_TYPES = ['Pear', 'Apple', 'Hourglass', 'Rectangle', 'Inverted Triangle'];
const SKIN_TONES = ['Fair', 'Wheatish', 'Medium', 'Olive', 'Deep'];
const GENDERS = ['Women', 'Men', 'Unisex'];

export default function FashionStylist() {
  const [step, setStep] = useState('form'); // form | loading | results
  const [prefs, setPrefs] = useState({
    occasion: 'College Farewell',
    customOccasion: '',
    budget: 5000,
    gender: 'Women',
    bodyType: 'Hourglass',
    skinTone: 'Wheatish',
    location: 'Delhi',
    weather: 'Warm',
    colors: 'Pastels, Cream',
    aesthetic: 'Old Money',
    brands: 'Zara, H&M, Myntra'
  });
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const [savedOutfits, setSavedOutfits] = useState([]);
  const [showSaved, setShowSaved] = useState(false);
  const [chatOpen, setChatOpen] = useState(false);
  const [chatMessages, setChatMessages] = useState([]);
  const [chatInput, setChatInput] = useState('');
  const [chatLoading, setChatLoading] = useState(false);
  const chatEndRef = useRef(null);

  // Load saved outfits
  useEffect(() => {
    (async () => {
      try {
        const res = await window.storage.list('outfit:');
        if (res?.keys?.length) {
          const items = [];
          for (const k of res.keys) {
            try {
              const r = await window.storage.get(k);
              if (r?.value) items.push({ key: k, ...JSON.parse(r.value) });
            } catch {}
          }
          setSavedOutfits(items);
        }
      } catch {}
    })();
  }, []);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [chatMessages]);

  const generateOutfit = async () => {
    setStep('loading');
    setError(null);
    const occasion = prefs.customOccasion || prefs.occasion;

    const systemPrompt = `You are a fashion stylist for the Indian market with deep knowledge of current trends across Pinterest, Myntra, Zara, H&M, Instagram, and fashion blogs. You respond ONLY with valid JSON, no preamble, no markdown fences.`;

    const userPrompt = `Style an outfit with these inputs:
- Occasion: ${occasion}
- Budget: ₹${prefs.budget} total
- Gender presentation: ${prefs.gender}
- Body type: ${prefs.bodyType}
- Skin tone: ${prefs.skinTone}
- Location: ${prefs.location}, India
- Weather: ${prefs.weather}
- Favorite colors: ${prefs.colors}
- Aesthetic: ${prefs.aesthetic}
- Preferred brands: ${prefs.brands}

Return JSON with this exact shape:
{
  "headline": "short 4-6 word styling concept",
  "trendInsight": "2-3 sentence summary of what's trending RIGHT NOW for this occasion/aesthetic in their city — be specific (e.g. 'satin maxi dresses, butter yellow, silver charm jewellery')",
  "outfit": {
    "top": { "item": "specific item name", "color": "color", "price": 0, "brand": "brand", "why": "1 sentence on why this works for body type/skin tone" },
    "bottom": { "item": "", "color": "", "price": 0, "brand": "", "why": "" },
    "shoes": { "item": "", "color": "", "price": 0, "brand": "", "why": "" },
    "accessories": [{ "item": "", "color": "", "price": 0, "brand": "" }],
    "makeup": "1-2 sentence makeup direction",
    "hairstyle": "1 sentence hairstyle"
  },
  "palette": ["#hex1", "#hex2", "#hex3", "#hex4", "#hex5"],
  "trendingNow": [
    { "name": "trend name", "popularity": 85, "note": "short note" },
    { "name": "", "popularity": 0, "note": "" },
    { "name": "", "popularity": 0, "note": "" }
  ],
  "celebrityInspo": "1 sentence about a similar look from a celebrity or style icon",
  "shoppingTips": "1-2 sentences on where to find these within budget"
}

CRITICAL: outfit prices (top + bottom + shoes + sum of accessories) must add up to AT MOST ₹${prefs.budget}. Prices in INR. Use realistic Indian retail prices. Make palette hex codes match the actual outfit colors. Trend popularity 60-95.`;

    try {
      const res = await fetch('https://api.anthropic.com/v1/messages', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          model: 'claude-sonnet-4-20250514',
          max_tokens: 2000,
          system: systemPrompt,
          messages: [{ role: 'user', content: userPrompt }]
        })
      });
      const data = await res.json();
      const text = data.content.map(c => c.text || '').join('').replace(/```json|```/g, '').trim();
      const parsed = JSON.parse(text);
      parsed._meta = { occasion, prefs: { ...prefs }, generatedAt: Date.now() };
      setResult(parsed);
      setChatMessages([]);
      setStep('results');
    } catch (e) {
      setError('Could not generate outfit. Try again.');
      setStep('form');
    }
  };

  const saveOutfit = async () => {
    if (!result) return;
    const key = `outfit:${Date.now()}`;
    try {
      await window.storage.set(key, JSON.stringify(result));
      setSavedOutfits(prev => [...prev, { key, ...result }]);
    } catch {}
  };

  const deleteSaved = async (key) => {
    try {
      await window.storage.delete(key);
      setSavedOutfits(prev => prev.filter(o => o.key !== key));
    } catch {}
  };

  const sendChat = async () => {
    if (!chatInput.trim() || chatLoading) return;
    const userMsg = chatInput.trim();
    setChatInput('');
    setChatLoading(true);
    const newMessages = [...chatMessages, { role: 'user', content: userMsg }];
    setChatMessages(newMessages);

    const context = result
      ? `The user is currently viewing an outfit you styled for them: ${JSON.stringify(result.outfit)}. Aesthetic: ${result._meta.prefs.aesthetic}. Occasion: ${result._meta.occasion}. Budget was ₹${result._meta.prefs.budget}.`
      : 'No outfit generated yet.';

    try {
      const res = await fetch('https://api.anthropic.com/v1/messages', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          model: 'claude-sonnet-4-20250514',
          max_tokens: 600,
          system: `You are a friendly fashion stylist chatting with a user. Keep responses concise (2-4 sentences max), warm, and specific. ${context}`,
          messages: newMessages
        })
      });
      const data = await res.json();
      const reply = data.content.map(c => c.text || '').join('');
      setChatMessages([...newMessages, { role: 'assistant', content: reply }]);
    } catch {
      setChatMessages([...newMessages, { role: 'assistant', content: 'Hmm, I lost my train of thought. Try again?' }]);
    } finally {
      setChatLoading(false);
    }
  };

  const shoppingURL = (item, brand) => {
    const q = encodeURIComponent(`${item} ${brand}`);
    const b = brand.toLowerCase();
    if (b.includes('zara')) return `https://www.zara.com/in/en/search?searchTerm=${q}`;
    if (b.includes('h&m') || b.includes('hm')) return `https://www2.hm.com/en_in/search-results.html?q=${q}`;
    return `https://www.myntra.com/${encodeURIComponent(item.replace(/\s+/g, '-').toLowerCase())}`;
  };

  return (
    <div style={{ minHeight: '100vh', background: 'var(--bg)', color: 'var(--ink)', fontFamily: 'var(--body)' }}>
      <style>{`
        :root {
          --bg: #f5efe6;
          --bg-card: #faf6ef;
          --ink: #2a2520;
          --ink-soft: #6b5f54;
          --rule: #d9cdb8;
          --accent: #8b3a2f;
          --accent-soft: #c89484;
          --gold: #b08456;
          --display: 'Cormorant Garamond', 'Playfair Display', Georgia, serif;
          --body: 'Inter', -apple-system, sans-serif;
          --mono: 'JetBrains Mono', monospace;
        }
        @import url('https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,300;0,400;0,500;0,600;0,700;1,400&family=Inter:wght@300;400;500;600&family=JetBrains+Mono:wght@400;500&display=swap');
        * { box-sizing: border-box; }
        body { margin: 0; }
        .display { font-family: var(--display); font-weight: 400; letter-spacing: -0.01em; }
        .italic { font-style: italic; }
        .mono { font-family: var(--mono); }
        .uppercase-label { font-size: 10px; letter-spacing: 0.2em; text-transform: uppercase; color: var(--ink-soft); font-weight: 500; }
        .btn {
          background: var(--ink); color: var(--bg); border: none; padding: 14px 28px;
          font-family: var(--body); font-size: 12px; letter-spacing: 0.2em; text-transform: uppercase;
          cursor: pointer; transition: all 0.3s ease; font-weight: 500;
        }
        .btn:hover { background: var(--accent); }
        .btn-ghost { background: transparent; color: var(--ink); border: 1px solid var(--ink); }
        .btn-ghost:hover { background: var(--ink); color: var(--bg); }
        input, select, textarea {
          background: transparent; border: none; border-bottom: 1px solid var(--rule);
          padding: 8px 0; font-family: var(--body); font-size: 15px; color: var(--ink); width: 100%;
          outline: none; transition: border-color 0.2s;
        }
        input:focus, select:focus, textarea:focus { border-bottom-color: var(--accent); }
        select { appearance: none; background-image: linear-gradient(45deg, transparent 50%, var(--ink-soft) 50%), linear-gradient(135deg, var(--ink-soft) 50%, transparent 50%); background-position: calc(100% - 12px) 14px, calc(100% - 7px) 14px; background-size: 5px 5px; background-repeat: no-repeat; padding-right: 24px; }
        .chip { display: inline-flex; align-items: center; padding: 6px 14px; border: 1px solid var(--rule); border-radius: 100px; font-size: 12px; cursor: pointer; transition: all 0.2s; background: transparent; color: var(--ink); }
        .chip.active { background: var(--ink); color: var(--bg); border-color: var(--ink); }
        .chip:hover:not(.active) { border-color: var(--ink); }
        .grain { position: fixed; inset: 0; pointer-events: none; opacity: 0.03; mix-blend-mode: multiply; background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 200 200' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.9'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E"); z-index: 1; }
        @keyframes fadeUp { from { opacity: 0; transform: translateY(16px); } to { opacity: 1; transform: translateY(0); } }
        .fade-in { animation: fadeUp 0.7s ease forwards; opacity: 0; }
        @keyframes spin { to { transform: rotate(360deg); } }
        .spin { animation: spin 1.2s linear infinite; }
        .swatch { width: 100%; aspect-ratio: 1; border-radius: 50%; }
        .rule { height: 1px; background: var(--rule); width: 100%; }
        .v-rule { width: 1px; background: var(--rule); }
        .outfit-card { background: var(--bg-card); padding: 28px; border: 1px solid var(--rule); position: relative; }
        .price-tag { font-family: var(--mono); font-size: 11px; color: var(--ink-soft); }
        .trend-bar { height: 2px; background: var(--rule); border-radius: 2px; overflow: hidden; }
        .trend-fill { height: 100%; background: var(--accent); transition: width 1s ease; }
        @media (max-width: 768px) {
          .desktop-only { display: none !important; }
        }
      `}</style>
      <div className="grain" />

      {/* Header */}
      <header style={{ borderBottom: '1px solid var(--rule)', padding: '24px 40px', display: 'flex', alignItems: 'center', justifyContent: 'space-between', position: 'sticky', top: 0, background: 'var(--bg)', zIndex: 10 }}>
        <div style={{ display: 'flex', alignItems: 'baseline', gap: '16px' }}>
          <h1 className="display" style={{ margin: 0, fontSize: '28px', letterSpacing: '-0.02em' }}>
            Atelier<span className="italic" style={{ color: 'var(--accent)' }}>.ai</span>
          </h1>
          <span className="uppercase-label desktop-only">Vol. I — The Trend Edit</span>
        </div>
        <div style={{ display: 'flex', gap: '20px', alignItems: 'center' }}>
          <button onClick={() => setShowSaved(true)} style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--ink)', display: 'flex', alignItems: 'center', gap: '6px', fontFamily: 'var(--body)', fontSize: '12px', letterSpacing: '0.1em', textTransform: 'uppercase' }}>
            <Bookmark size={14} /> Saved {savedOutfits.length > 0 && `(${savedOutfits.length})`}
          </button>
        </div>
      </header>

      {/* FORM */}
      {step === 'form' && (
        <main style={{ maxWidth: '1100px', margin: '0 auto', padding: '60px 40px 120px' }}>
          <div className="fade-in" style={{ marginBottom: '60px' }}>
            <p className="uppercase-label" style={{ marginBottom: '20px' }}>— Personal Styling, Algorithmically</p>
            <h2 className="display" style={{ fontSize: 'clamp(48px, 7vw, 88px)', lineHeight: 0.95, margin: '0 0 24px', maxWidth: '900px', fontWeight: 300 }}>
              Tell us the <span className="italic" style={{ color: 'var(--accent)' }}>occasion</span>.<br />
              We'll write the <span className="italic" style={{ color: 'var(--accent)' }}>look</span>.
            </h2>
            <p style={{ fontSize: '16px', color: 'var(--ink-soft)', maxWidth: '560px', lineHeight: 1.6 }}>
              An AI-powered fashion editor that reads the room — your occasion, body, budget, the weather, the city you're in — and styles a complete outfit informed by what's actually trending right now.
            </p>
          </div>

          <div className="rule fade-in" style={{ animationDelay: '0.1s', marginBottom: '48px' }} />

          <div className="fade-in" style={{ animationDelay: '0.2s', display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: '48px 60px' }}>
            <div>
              <p className="uppercase-label" style={{ marginBottom: '20px' }}>01 — The Occasion</p>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px', marginBottom: '16px' }}>
                {OCCASIONS.map(o => (
                  <button key={o} className={`chip ${prefs.occasion === o ? 'active' : ''}`} onClick={() => setPrefs({ ...prefs, occasion: o, customOccasion: '' })}>{o}</button>
                ))}
              </div>
              <input placeholder="Or describe your own…" value={prefs.customOccasion} onChange={e => setPrefs({ ...prefs, customOccasion: e.target.value })} />
            </div>

            <div>
              <p className="uppercase-label" style={{ marginBottom: '20px' }}>02 — Budget (₹)</p>
              <input type="number" value={prefs.budget} onChange={e => setPrefs({ ...prefs, budget: +e.target.value })} style={{ fontSize: '32px', fontFamily: 'var(--display)' }} />
              <div style={{ display: 'flex', gap: '8px', marginTop: '12px' }}>
                {[2000, 5000, 10000, 25000].map(b => (
                  <button key={b} className={`chip ${prefs.budget === b ? 'active' : ''}`} onClick={() => setPrefs({ ...prefs, budget: b })}>₹{b.toLocaleString()}</button>
                ))}
              </div>
            </div>

            <div>
              <p className="uppercase-label" style={{ marginBottom: '20px' }}>03 — Style Direction</p>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px' }}>
                {AESTHETICS.map(a => (
                  <button key={a} className={`chip ${prefs.aesthetic === a ? 'active' : ''}`} onClick={() => setPrefs({ ...prefs, aesthetic: a })}>{a}</button>
                ))}
              </div>
            </div>

            <div>
              <p className="uppercase-label" style={{ marginBottom: '20px' }}>04 — Body</p>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '24px' }}>
                <div>
                  <label className="uppercase-label" style={{ fontSize: '9px' }}>Presents As</label>
                  <select value={prefs.gender} onChange={e => setPrefs({ ...prefs, gender: e.target.value })}>
                    {GENDERS.map(g => <option key={g}>{g}</option>)}
                  </select>
                </div>
                <div>
                  <label className="uppercase-label" style={{ fontSize: '9px' }}>Body Type</label>
                  <select value={prefs.bodyType} onChange={e => setPrefs({ ...prefs, bodyType: e.target.value })}>
                    {BODY_TYPES.map(b => <option key={b}>{b}</option>)}
                  </select>
                </div>
                <div>
                  <label className="uppercase-label" style={{ fontSize: '9px' }}>Skin Tone</label>
                  <select value={prefs.skinTone} onChange={e => setPrefs({ ...prefs, skinTone: e.target.value })}>
                    {SKIN_TONES.map(s => <option key={s}>{s}</option>)}
                  </select>
                </div>
                <div>
                  <label className="uppercase-label" style={{ fontSize: '9px' }}>City</label>
                  <input value={prefs.location} onChange={e => setPrefs({ ...prefs, location: e.target.value })} />
                </div>
              </div>
            </div>

            <div>
              <p className="uppercase-label" style={{ marginBottom: '20px' }}>05 — Weather</p>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px' }}>
                {['Cold', 'Cool', 'Mild', 'Warm', 'Hot', 'Monsoon'].map(w => (
                  <button key={w} className={`chip ${prefs.weather === w ? 'active' : ''}`} onClick={() => setPrefs({ ...prefs, weather: w })}>{w}</button>
                ))}
              </div>
            </div>

            <div>
              <p className="uppercase-label" style={{ marginBottom: '20px' }}>06 — Colours You Love</p>
              <input placeholder="e.g. pastels, cream, sage" value={prefs.colors} onChange={e => setPrefs({ ...prefs, colors: e.target.value })} />
            </div>

            <div style={{ gridColumn: '1 / -1' }}>
              <p className="uppercase-label" style={{ marginBottom: '20px' }}>07 — Preferred Brands (Optional)</p>
              <input placeholder="Zara, H&M, Myntra, Westside…" value={prefs.brands} onChange={e => setPrefs({ ...prefs, brands: e.target.value })} />
            </div>
          </div>

          {error && <p style={{ color: 'var(--accent)', marginTop: '24px' }}>{error}</p>}

          <div className="fade-in" style={{ animationDelay: '0.3s', marginTop: '60px', display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '24px' }}>
            <p className="display italic" style={{ fontSize: '22px', color: 'var(--ink-soft)', margin: 0, maxWidth: '500px' }}>
              "Style is a way to say who you are without having to speak."
              <span style={{ display: 'block', fontSize: '11px', fontStyle: 'normal', fontFamily: 'var(--body)', letterSpacing: '0.2em', textTransform: 'uppercase', marginTop: '8px' }}>— Rachel Zoe</span>
            </p>
            <button className="btn" onClick={generateOutfit} style={{ padding: '18px 36px' }}>
              <Sparkles size={14} style={{ display: 'inline', marginRight: '10px', verticalAlign: 'middle' }} />
              Style Me
            </button>
          </div>
        </main>
      )}

      {/* LOADING */}
      {step === 'loading' && (
        <main style={{ minHeight: '70vh', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', textAlign: 'center', padding: '40px' }}>
          <Loader2 size={32} className="spin" style={{ color: 'var(--accent)' }} />
          <h2 className="display italic" style={{ fontSize: '36px', margin: '24px 0 8px', fontWeight: 300 }}>Reading the room…</h2>
          <p style={{ color: 'var(--ink-soft)', fontSize: '14px', maxWidth: '400px' }}>
            Cross-referencing your brief against current trends, colour palettes, and what's selling now.
          </p>
        </main>
      )}

      {/* RESULTS */}
      {step === 'results' && result && (
        <main style={{ maxWidth: '1200px', margin: '0 auto', padding: '40px' }}>
          {/* Editorial Header */}
          <div className="fade-in" style={{ marginBottom: '48px' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: '24px', flexWrap: 'wrap', marginBottom: '24px' }}>
              <div>
                <p className="uppercase-label">The Look — {result._meta.occasion} · {result._meta.prefs.location}</p>
                <h2 className="display" style={{ fontSize: 'clamp(40px, 6vw, 72px)', lineHeight: 1, margin: '12px 0 0', fontWeight: 300, maxWidth: '800px' }}>
                  <span className="italic">{result.headline}</span>
                </h2>
              </div>
              <div style={{ display: 'flex', gap: '12px' }}>
                <button className="btn-ghost btn" onClick={() => setStep('form')}>Restyle</button>
                <button className="btn" onClick={saveOutfit}><Bookmark size={14} style={{ marginRight: '8px', verticalAlign: 'middle' }} />Save</button>
              </div>
            </div>
            <div className="rule" style={{ marginTop: '32px' }} />
          </div>

          {/* Trend Insight */}
          <div className="fade-in" style={{ animationDelay: '0.1s', display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: '60px', marginBottom: '60px' }}>
            <div>
              <p className="uppercase-label" style={{ marginBottom: '16px' }}><TrendingUp size={11} style={{ display: 'inline', marginRight: '6px' }} />The Trend Brief</p>
              <p className="display" style={{ fontSize: '22px', lineHeight: 1.4, margin: 0, fontWeight: 400 }}>{result.trendInsight}</p>
            </div>
            <div>
              <p className="uppercase-label" style={{ marginBottom: '16px' }}><Palette size={11} style={{ display: 'inline', marginRight: '6px' }} />The Palette</p>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(5, 1fr)', gap: '12px' }}>
                {result.palette.map((c, i) => (
                  <div key={i}>
                    <div className="swatch" style={{ background: c, border: '1px solid var(--rule)' }} />
                    <p className="mono" style={{ fontSize: '10px', textAlign: 'center', marginTop: '8px', color: 'var(--ink-soft)' }}>{c}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* Outfit Grid */}
          <div className="fade-in" style={{ animationDelay: '0.2s', marginBottom: '60px' }}>
            <p className="uppercase-label" style={{ marginBottom: '24px' }}><ShoppingBag size={11} style={{ display: 'inline', marginRight: '6px' }} />The Outfit · Total ₹{(result.outfit.top.price + result.outfit.bottom.price + result.outfit.shoes.price + result.outfit.accessories.reduce((s, a) => s + a.price, 0)).toLocaleString()}</p>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '20px' }}>
              {[
                { label: 'Top', data: result.outfit.top },
                { label: 'Bottom', data: result.outfit.bottom },
                { label: 'Footwear', data: result.outfit.shoes }
              ].map((piece, i) => (
                <div key={i} className="outfit-card">
                  <p className="uppercase-label" style={{ marginBottom: '12px' }}>{piece.label}</p>
                  <h3 className="display" style={{ fontSize: '24px', margin: '0 0 4px', fontWeight: 500 }}>{piece.data.item}</h3>
                  <p style={{ fontSize: '13px', color: 'var(--ink-soft)', margin: '0 0 16px' }}>{piece.data.color} · {piece.data.brand}</p>
                  <p style={{ fontSize: '13px', lineHeight: 1.5, color: 'var(--ink)', margin: '0 0 20px', fontStyle: 'italic', borderLeft: '2px solid var(--accent-soft)', paddingLeft: '12px' }}>{piece.data.why}</p>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <span className="price-tag">₹{piece.data.price.toLocaleString()}</span>
                    <a href={shoppingURL(piece.data.item, piece.data.brand)} target="_blank" rel="noopener noreferrer" style={{ fontSize: '11px', letterSpacing: '0.15em', textTransform: 'uppercase', color: 'var(--accent)', textDecoration: 'none', borderBottom: '1px solid var(--accent)' }}>Shop <ArrowRight size={10} style={{ display: 'inline' }} /></a>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Accessories + Beauty */}
          <div className="fade-in" style={{ animationDelay: '0.3s', display: 'grid', gridTemplateColumns: '1.5fr 1fr', gap: '40px', marginBottom: '60px' }}>
            <div className="outfit-card">
              <p className="uppercase-label" style={{ marginBottom: '20px' }}>Accessories</p>
              {result.outfit.accessories.map((acc, i) => (
                <div key={i} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '14px 0', borderBottom: i < result.outfit.accessories.length - 1 ? '1px solid var(--rule)' : 'none' }}>
                  <div>
                    <p className="display" style={{ fontSize: '18px', margin: 0 }}>{acc.item}</p>
                    <p style={{ fontSize: '12px', color: 'var(--ink-soft)', margin: '4px 0 0' }}>{acc.color} · {acc.brand}</p>
                  </div>
                  <span className="price-tag">₹{acc.price.toLocaleString()}</span>
                </div>
              ))}
            </div>
            <div>
              <div style={{ marginBottom: '32px' }}>
                <p className="uppercase-label" style={{ marginBottom: '12px' }}>Beauty</p>
                <p className="display italic" style={{ fontSize: '20px', margin: 0, lineHeight: 1.4 }}>"{result.outfit.makeup}"</p>
              </div>
              <div>
                <p className="uppercase-label" style={{ marginBottom: '12px' }}>Hair</p>
                <p className="display italic" style={{ fontSize: '20px', margin: 0, lineHeight: 1.4 }}>"{result.outfit.hairstyle}"</p>
              </div>
            </div>
          </div>

          {/* Trending Now */}
          <div className="fade-in" style={{ animationDelay: '0.4s', marginBottom: '60px' }}>
            <div style={{ display: 'flex', alignItems: 'baseline', justifyContent: 'space-between', marginBottom: '24px' }}>
              <p className="uppercase-label">Trending Now · {result._meta.prefs.location}</p>
              <p className="uppercase-label" style={{ fontStyle: 'italic' }}>Popularity Index</p>
            </div>
            {result.trendingNow.map((t, i) => (
              <div key={i} style={{ padding: '20px 0', borderBottom: '1px solid var(--rule)' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', marginBottom: '8px' }}>
                  <h4 className="display" style={{ fontSize: '24px', margin: 0, fontWeight: 400 }}><span className="mono" style={{ fontSize: '12px', color: 'var(--ink-soft)', marginRight: '16px' }}>0{i + 1}</span>{t.name}</h4>
                  <span className="mono" style={{ fontSize: '14px', color: 'var(--accent)' }}>{t.popularity}%</span>
                </div>
                <div className="trend-bar" style={{ marginBottom: '8px' }}>
                  <div className="trend-fill" style={{ width: `${t.popularity}%` }} />
                </div>
                <p style={{ fontSize: '13px', color: 'var(--ink-soft)', margin: 0 }}>{t.note}</p>
              </div>
            ))}
          </div>

          {/* Celebrity inspo + shopping */}
          <div className="fade-in" style={{ animationDelay: '0.5s', display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: '40px', padding: '40px', background: 'var(--ink)', color: 'var(--bg)', marginBottom: '60px' }}>
            <div>
              <p className="uppercase-label" style={{ color: 'var(--accent-soft)', marginBottom: '12px' }}>Spotted</p>
              <p className="display italic" style={{ fontSize: '22px', margin: 0, lineHeight: 1.4, color: 'var(--bg)' }}>{result.celebrityInspo}</p>
            </div>
            <div>
              <p className="uppercase-label" style={{ color: 'var(--accent-soft)', marginBottom: '12px' }}>Where To Buy</p>
              <p style={{ fontSize: '15px', margin: 0, lineHeight: 1.5, color: 'var(--bg)' }}>{result.shoppingTips}</p>
            </div>
          </div>
        </main>
      )}

      {/* Saved drawer */}
      {showSaved && (
        <div style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.4)', zIndex: 50 }} onClick={() => setShowSaved(false)}>
          <aside style={{ position: 'absolute', right: 0, top: 0, bottom: 0, width: 'min(440px, 90vw)', background: 'var(--bg)', padding: '32px', overflowY: 'auto' }} onClick={e => e.stopPropagation()}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '32px' }}>
              <h3 className="display" style={{ margin: 0, fontSize: '28px' }}>Saved Looks</h3>
              <button onClick={() => setShowSaved(false)} style={{ background: 'none', border: 'none', cursor: 'pointer' }}><X size={20} /></button>
            </div>
            {savedOutfits.length === 0 ? (
              <p style={{ color: 'var(--ink-soft)', fontSize: '14px' }}>Nothing saved yet. Generate a look and tap save.</p>
            ) : savedOutfits.map(o => (
              <div key={o.key} style={{ padding: '20px 0', borderBottom: '1px solid var(--rule)' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: '12px' }}>
                  <div style={{ flex: 1 }}>
                    <p className="uppercase-label">{o._meta?.occasion}</p>
                    <h4 className="display italic" style={{ fontSize: '20px', margin: '6px 0' }}>{o.headline}</h4>
                    <div style={{ display: 'flex', gap: '4px', marginTop: '8px' }}>
                      {o.palette?.slice(0, 5).map((c, i) => <div key={i} style={{ width: '20px', height: '20px', borderRadius: '50%', background: c, border: '1px solid var(--rule)' }} />)}
                    </div>
                  </div>
                  <button onClick={() => deleteSaved(o.key)} style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--ink-soft)' }}><X size={16} /></button>
                </div>
              </div>
            ))}
          </aside>
        </div>
      )}

      {/* Chat FAB */}
      {step === 'results' && (
        <>
          <button onClick={() => setChatOpen(!chatOpen)} style={{ position: 'fixed', bottom: '32px', right: '32px', width: '60px', height: '60px', borderRadius: '50%', background: 'var(--accent)', color: 'var(--bg)', border: 'none', cursor: 'pointer', boxShadow: '0 8px 24px rgba(139,58,47,0.3)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 40 }}>
            {chatOpen ? <X size={22} /> : <MessageCircle size={22} />}
          </button>
          {chatOpen && (
            <div style={{ position: 'fixed', bottom: '110px', right: '32px', width: 'min(380px, calc(100vw - 64px))', height: '500px', background: 'var(--bg-card)', border: '1px solid var(--rule)', display: 'flex', flexDirection: 'column', zIndex: 40, boxShadow: '0 20px 60px rgba(0,0,0,0.15)' }}>
              <div style={{ padding: '20px', borderBottom: '1px solid var(--rule)' }}>
                <p className="uppercase-label">Ask the Stylist</p>
                <p className="display italic" style={{ margin: '4px 0 0', fontSize: '18px' }}>What else would you like to know?</p>
              </div>
              <div style={{ flex: 1, overflowY: 'auto', padding: '20px' }}>
                {chatMessages.length === 0 && (
                  <div>
                    <p style={{ fontSize: '13px', color: 'var(--ink-soft)', marginBottom: '12px' }}>Try asking:</p>
                    {['What earrings would also work?', 'Can I swap the shoes for sneakers?', 'How do I dress this down?'].map(q => (
                      <button key={q} onClick={() => { setChatInput(q); }} style={{ display: 'block', width: '100%', textAlign: 'left', background: 'transparent', border: '1px solid var(--rule)', padding: '10px 14px', marginBottom: '8px', cursor: 'pointer', fontSize: '13px', color: 'var(--ink)', fontFamily: 'var(--body)' }}>"{q}"</button>
                    ))}
                  </div>
                )}
                {chatMessages.map((m, i) => (
                  <div key={i} style={{ marginBottom: '14px', display: 'flex', justifyContent: m.role === 'user' ? 'flex-end' : 'flex-start' }}>
                    <div style={{ maxWidth: '85%', padding: '10px 14px', background: m.role === 'user' ? 'var(--ink)' : 'transparent', color: m.role === 'user' ? 'var(--bg)' : 'var(--ink)', border: m.role === 'assistant' ? '1px solid var(--rule)' : 'none', fontSize: '14px', lineHeight: 1.5 }}>
                      {m.content}
                    </div>
                  </div>
                ))}
                {chatLoading && <Loader2 size={16} className="spin" style={{ color: 'var(--accent)' }} />}
                <div ref={chatEndRef} />
              </div>
              <div style={{ padding: '16px', borderTop: '1px solid var(--rule)', display: 'flex', gap: '8px' }}>
                <input value={chatInput} onChange={e => setChatInput(e.target.value)} onKeyDown={e => e.key === 'Enter' && sendChat()} placeholder="Ask anything…" style={{ flex: 1, borderBottom: 'none' }} />
                <button onClick={sendChat} disabled={chatLoading || !chatInput.trim()} style={{ background: 'var(--ink)', color: 'var(--bg)', border: 'none', width: '40px', height: '40px', cursor: 'pointer', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                  <Send size={14} />
                </button>
              </div>
            </div>
          )}
        </>
      )}

      {/* Footer */}
      <footer style={{ borderTop: '1px solid var(--rule)', padding: '40px', textAlign: 'center' }}>
        <p className="uppercase-label">Atelier.ai · A prototype · Real scraping & vision models pending backend</p>
      </footer>
    </div>
  );
}
