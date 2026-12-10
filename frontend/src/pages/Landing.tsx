import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import {
  ArrowDown,
  ArrowRight,
  ArrowUpRight,
  Check,
  ChevronRight,
  ClipboardCheck,
  Fingerprint,
  Menu,
  ShieldCheck,
  X,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import { Brand } from '../components/Brand'
import levels from '../../../backend/app/services/triage_labels.json'
import ScenarioFigures from './ScenarioFigures'
import './landing.css'

const HeartScene = lazy(() => import('./HeartScene'))
const stages = [
  [
    'Patient intake',
    'Record the complaint in the patient’s own words, along with history and available measurements.',
  ],
  ['Vital validation', 'Check entries and explicitly record unavailable readings.'],
  [
    'Emergency safety check',
    'Independent rules can raise an alert during intake, before a model assessment runs.',
  ],
  [
    'Model assessment',
    'The classifiers suggest a priority and department when the information supports a recommendation.',
  ],
  [
    'Nurse review',
    'A nurse checks symptoms, confirms the recommendation or records a different decision.',
  ],
  ['Priority queue', 'Confirmed priorities guide the queue. Visits needing review remain visible.'],
]
const languages = [
  ['English', 'en', 'I have a fever but no cough.'],
  ['తెలుగు', 'te', 'నాకు జ్వరం ఉంది. దగ్గు లేదు.'],
  ['हिन्दी', 'hi', 'मुझे बुखार है। खाँसी नहीं है।'],
]
const previews = [
  ['dashboard', 'Dashboard'],
  ['intake', 'New patient'],
  ['alerts', 'Emergency alerts'],
  ['assessment', 'Patient assessment'],
  ['queue', 'Patient queue'],
  ['analytics', 'Analytics'],
]
const engine = [
  [
    'Priority and department',
    'Two XGBoost classifiers use the recorded visit to suggest a triage level and department.',
  ],
  [
    'When a visit needs review',
    'Missing readings, uncertain symptoms or low model scores can leave a recommendation open for staff review.',
  ],
  [
    'Independent safety rules',
    'The emergency check runs separately from the classifiers and can flag a visit even when a model is unavailable.',
  ],
]
function Launch({ short = false }: { short?: boolean }) {
  return (
    <Link to="/workspace" className="launch">
      {short ? 'Launch workspace' : 'Launch clinical workspace'}
      <ArrowUpRight size={17} />
    </Link>
  )
}

function Workflow() {
  const list = useRef<HTMLOListElement>(null)
  const [active, setActive] = useState(0)
  useEffect(() => {
    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries)
          if (entry.isIntersecting) setActive(Number((entry.target as HTMLElement).dataset.index))
      },
      { rootMargin: '-25% 0px -45%' },
    )
    for (const item of list.current?.children ?? []) observer.observe(item)
    return () => observer.disconnect()
  }, [])
  return (
    <section id="workflow" className="land-section split-section">
      <div className="section-intro">
        <span className="section-label">How it works</span>
        <h2>
          From first words
          <br />
          to next steps.
        </h2>
        <p>One visit, from the first reading to a nurse-reviewed place in the queue.</p>
      </div>
      <ol className="flow-list" ref={list}>
        {stages.map(([title, body], i) => (
          <li data-index={i} data-active={i === active} key={title}>
            <span>{String(i + 1).padStart(2, '0')}</span>
            <div>
              <h3>{title}</h3>
              <p>{body}</p>
            </div>
          </li>
        ))}
      </ol>
    </section>
  )
}
export default function Landing() {
  const [menu, setMenu] = useState(false),
    [priority, setPriority] = useState(true),
    [level, setLevel] = useState(1)
  const [language, setLanguage] = useState(0),
    [confirmed, setConfirmed] = useState(false),
    [preview, setPreview] = useState(0)
  const links = [
    ['Overview', 'overview'],
    ['Technology', 'technology'],
    ['How it works', 'workflow'],
    ['Safety', 'safety'],
  ]
  const levelNames: Record<string, string> = levels
  useEffect(() => {
    if (location.hash) document.getElementById(location.hash.slice(1))?.scrollIntoView()
  }, [])
  return (
    <div className="landing">
      <a className="skip-link" href="#overview">
        Skip to overview
      </a>
      <header className="land-nav">
        <div className="land-nav-inner">
          <a href="#overview" aria-label="OPD Triage overview">
            <Brand />
          </a>
          <nav className={menu ? 'site-links open' : 'site-links'} aria-label="Product navigation">
            {links.map(([name, id]) => (
              <a key={id} href={'#' + id} onClick={() => setMenu(false)}>
                {name}
              </a>
            ))}
          </nav>
          <Launch short />
          <button
            className="land-menu"
            aria-label={menu ? 'Close menu' : 'Open menu'}
            aria-expanded={menu}
            onClick={() => setMenu(!menu)}
          >
            {menu ? <X /> : <Menu />}
          </button>
        </div>
      </header>
      <main>
        <section id="overview" className="hero">
          <div className="hero-field" aria-hidden="true" />
          <div className="hero-inner">
            <div className="hero-copy">
              <div className="hero-kicker">
                <i /> Outpatient triage assistant
              </div>
              <h1>
                Intelligence at
                <br />
                the <em>frontline.</em>
              </h1>
              <p>
                Help nurses recognise urgency, review symptoms and prioritise patients when every second
                matters.
              </p>
              <div className="hero-actions">
                <Launch />
                <a href="#technology">
                  Explore the technology <ArrowRight size={16} />
                </a>
              </div>
            </div>
            <figure className="heart" aria-label="Illustrative three-dimensional point study of a heart">
              <div className="orbit o1" />
              <div className="orbit o2" />
              <div className="orbit o3" />
              <img className="heart-still" src="/cardiac-study.webp" alt="" width="660" height="660" />
              <Suspense fallback={null}>
                <HeartScene />
              </Suspense>
              <figcaption>
                <i /> Cardiac anatomy <span>/ Illustrative model</span>
              </figcaption>
            </figure>
          </div>
          <div className="hero-bottom">
            <a href="#challenge">
              <ArrowDown size={16} /> Scroll to explore
            </a>
            <span>
              Zenith 2K26 <b>/</b> Team M1887
            </span>
          </div>
        </section>
        <section id="challenge" className="land-section">
          <span className="section-label">The challenge</span>
          <h2>A waiting room under pressure.</h2>
          <p>Figures from the Zenith 2K26 problem statement.</p>
          <ScenarioFigures />
          <div className="queue-demo">
            <div>
              <h3>Who gets seen first?</h3>
              <p>Compare the same three fictional arrivals.</p>
              <div className="switches">
                {['Arrival order', 'Clinical priority'].map((name, i) => (
                  <button key={name} aria-pressed={priority === !!i} onClick={() => setPriority(!!i)}>
                    {name}
                  </button>
                ))}
              </div>
            </div>
            <ol>
              {(priority ? [1, 2, 0] : [0, 1, 2]).map((i) => (
                <li key={i}>
                  <span>09:0{i * 2}</span>
                  <strong>Patient {String.fromCharCode(65 + i)}</strong>
                  <span className={'priority-text p' + [4, 1, 3][i]}>Level {[4, 1, 3][i]}</span>
                </li>
              ))}
            </ol>
          </div>
        </section>
        <Workflow />
        <section className="land-section split-section" id="technology">
          <div>
            <span className="section-label">Technology</span>
            <h2>
              Inside the
              <br />
              assessment.
            </h2>
          </div>
          <div className="engine">
            {engine.map(([name, description], i) => (
              <details key={name} open={i === 0 || undefined}>
                <summary>
                  {name}
                  <ChevronRight size={18} />
                </summary>
                <p>{description}</p>
              </details>
            ))}
          </div>
        </section>
        <section className="land-section split-section">
          <div>
            <span className="section-label">Language support</span>
            <h2>
              In the patient’s
              <br />
              own words.
            </h2>
            <p>Explore a fictional complaint and the symptom record a nurse reviews.</p>
          </div>
          <div className="language-demo">
            <div className="switches">
              {languages.map(([label, lang], i) => (
                <button
                  key={lang}
                  lang={lang}
                  aria-pressed={i === language}
                  onClick={() => {
                    setLanguage(i)
                    setConfirmed(false)
                  }}
                >
                  {label}
                </button>
              ))}
            </div>
            <blockquote lang={languages[language][1]}>“{languages[language][2]}”</blockquote>
            <dl>
              <div>
                <dt>Recognised symptom</dt>
                <dd>Fever</dd>
              </div>
              <div>
                <dt>Negated symptom</dt>
                <dd>Cough</dd>
              </div>
            </dl>
            <button className="demo-confirm" disabled={confirmed} onClick={() => setConfirmed(true)}>
              <Check size={16} />
              {confirmed ? 'Symptoms confirmed in this example' : 'Confirm example symptoms'}
            </button>
          </div>
        </section>
        <section className="land-section">
          <span className="section-label">Priority queue</span>
          <h2>Five levels of urgency.</h2>
          <div className="level-tabs">
            {Object.entries(levels).map(([n]) => (
              <button
                className={'p' + n}
                key={n}
                aria-pressed={level === +n}
                onClick={() => setLevel(+n)}
              >
                <i />
                Level {n}
              </button>
            ))}
          </div>
          <div className="level-detail" aria-live="polite">
            <strong>{levelNames[level]}</strong>
            <span>Level {level} of 5 · Arrival time orders patients within this priority.</span>
          </div>
        </section>
        <section id="safety" className="land-section safety">
          <span className="section-label">Clinical safety</span>
          <h2>Staff make the final call.</h2>
          <div className="safety-list">
            {(
              [
                [
                  ShieldCheck,
                  'Independent alerts',
                  'Emergency flags remain available even without a model prediction.',
                ],
                [
                  ClipboardCheck,
                  'Nurse oversight',
                  'Staff review uncertainty and can approve or override a suggestion.',
                ],
                [
                  Fingerprint,
                  'Traceable decisions',
                  'Authenticated staff can review the original complaint, revisions and recorded reasons.',
                ],
              ] as const
            ).map(([Icon, title, copy]) => {
              return (
                <article key={String(title)}>
                  <Icon size={24} />
                  <h3>{String(title)}</h3>
                  <p>{String(copy)}</p>
                </article>
              )
            })}
          </div>
          <p className="safety-note">
            Research and hackathon prototype. Not clinically validated. Use fictional patient
            information.
          </p>
        </section>
        <section className="land-section preview-section">
          <span className="section-label">Workspace preview</span>
          <h2>At the nurse’s desk.</h2>
          <div className="preview-tabs">
            {previews.map(([key, name], i) => (
              <button key={key} aria-pressed={preview === i} onClick={() => setPreview(i)}>
                {name}
              </button>
            ))}
          </div>
          <figure>
            <img
              loading="lazy"
              width="1360"
              height="880"
              src={'/previews/' + previews[preview][0] + '.webp'}
              alt={previews[preview][1] + ' in the clinical workspace with fictional demo records'}
            />
            <figcaption>Clinical workspace · Fictional demo records</figcaption>
          </figure>
        </section>
        <section className="land-section final-cta">
          <h2>Explore the workspace.</h2>
          <Launch />
        </section>
      </main>
      <footer className="land-footer">
        <Brand />
        <span>Zenith 2K26 · Team M1887</span>
        <a href="https://github.com/prudviraj12/OPD_triage">
          GitHub <ArrowUpRight size={14} />
        </a>
      </footer>
    </div>
  )
}
