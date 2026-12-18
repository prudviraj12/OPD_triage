import { useText } from '../../app/language'
import { LanguagePicker } from '../../app/language'
import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import { ArrowDown, ArrowRight, ArrowUpRight, Menu, X } from 'lucide-react'
import { Link } from 'react-router-dom'
import { Brand } from '../../components/layout/Brand'
import levels from '../../../../backend/app/services/assessments/triage_labels.json'
import CareAtlas from './CareAtlas'
import './landing.css'

const HeartScene = lazy(() => import('./HeartScene'))
const chapters = [
  'Every second matters',
  'Inside the heart',
  'A patient arrives',
  'In their own words',
  'Triage and safety',
  'A connected hospital',
  'Choose your path',
]
const ids = ['home', 'anatomy', 'how-it-works', 'language', 'safety', 'hospital', 'paths']
const paths = [
  ['Patient', '/patient', 'Check in and follow your own visit.'],
  ['Nurse', '/workspace', 'Assess patients and manage the queue.'],
  ['Management', '/management', 'Review service activity and waiting times.'],
]
const examples = [
  ['English', 'en', 'I have a fever. No cough. Maybe a headache.'],
  ['తెలుగు', 'te', 'నాకు జ్వరం ఉంది. దగ్గు లేదు. తలనొప్పి ఉండవచ్చు.'],
  ['हिन्दी', 'hi', 'मुझे बुखार है। खाँसी नहीं है। शायद सिरदर्द है।'],
]
const anatomy = [
  ['Surface vessels', 'Branches trace the outer surface of the heart.'],
  ['Great vessels', 'The large vessels connect the heart to the circulation.'],
]
const previews = [
  ['dashboard', 'Dashboard'],
  ['intake', 'New patient'],
  ['alerts', 'Emergency alerts'],
  ['assessment', 'Patient assessment'],
  ['queue', 'Patient queue'],
  ['analytics', 'Analytics'],
]
const colors = [
  [241, 237, 228],
  [225, 203, 189],
  [65, 31, 44],
  [227, 233, 216],
  [220, 232, 224],
  [211, 224, 214],
  [241, 237, 228],
]
function Launch() {
  const t = useText()
  return (
    <Link className="launch" to="/workspace">
      {t("Launch workspace")} <ArrowUpRight size={16} />
    </Link>
  )
}
export default function Landing() {
  const t = useText()
  const root = useRef<HTMLDivElement>(null),
    timeline = useRef(0),
    focus = useRef(0)
  const [pathFocus, setPathFocus] = useState(-1)
  const [chapter, setChapter] = useState(0),
    [menu, setMenu] = useState(false),
    [spot, setSpot] = useState(0),
    [language, setLanguage] = useState(0),
    [confirmed, setConfirmed] = useState(false),
    [level, setLevel] = useState(1),
    [priority, setPriority] = useState(true),
    [preview, setPreview] = useState(0)
  const [reduced, setReduced] = useState(() => matchMedia('(prefers-reduced-motion: reduce)').matches)
  useEffect(() => {
    const media = matchMedia('(prefers-reduced-motion: reduce)')
    const change = () => setReduced(media.matches)
    media.addEventListener('change', change)
    return () => media.removeEventListener('change', change)
  }, [])
  useEffect(() => {
    const sections = Array.from(root.current!.querySelectorAll<HTMLElement>('section[data-chapter]'))
    function update() {
      const nav = root.current!.querySelector('header')!.offsetHeight
      const positions = sections.map((s) => s.getBoundingClientRect().top - nav)
      let index = 0
      while (index < 6 && positions[index + 1] <= 0) index++
      const fraction =
        index === 6
          ? 0
          : Math.min(1, Math.max(0, -positions[index] / (positions[index + 1] - positions[index])))
      const p = index + fraction
      timeline.current = reduced ? Math.round(p) : p
      setChapter(Math.round(p))
      const t = reduced ? Math.round(fraction) : fraction * fraction * (3 - 2 * fraction)
      const rgb = colors[index].map((v, i) =>
        Math.round(v + (colors[Math.min(6, index + 1)][i] - v) * t),
      )
      const style = root.current!.style
      style.setProperty('--paper', 'rgb(' + rgb.join(',') + ')')
      style.setProperty('--ink', rgb[0] < 149 ? '#fff7eb' : '#202c27')
      style.setProperty('--heart-alpha', String(Math.max(0, Math.min(1, (2 - timeline.current) * 1.65))))
      style.setProperty(
        '--flow-alpha',
        String(Math.min(1, Math.max(0, (timeline.current - 1.22) * 1.65))),
      )
      style.setProperty('--chart-angle', reduced ? '0deg' : p * 9 + 'deg')
    }
    update()
    window.addEventListener('scroll', update, { passive: true })
    window.addEventListener('resize', update)
    const observer = new ResizeObserver(update)
    sections.forEach((s) => observer.observe(s))
    return () => {
      window.removeEventListener('scroll', update)
      window.removeEventListener('resize', update)
      observer.disconnect()
    }
  }, [reduced])
  useEffect(() => {
    if (location.hash) document.getElementById(location.hash.slice(1))?.scrollIntoView()
  }, [])
  const links = (
    <>
      <a href="#home">{t("Home")}</a>
      <a href="#how-it-works">How it works</a>
      {paths.map(([name, to]) => (
        <Link key={to} to={to}>
          {name}
        </Link>
      ))}
    </>
  )
  const texts = [
    <>
      <span className="folio">
        <i /> OPD Triage Assistant
      </span>
      <h1>
        Every second <br />
        <em>matters.</em>
      </h1>
      <p>A journey from the human heart to the people making decisions at the front desk.</p>
      <div className="hero-tools">
        <a className="journey-btn" href="#anatomy">
          Explore the experience <ArrowDown size={16} />
        </a>
        <a href="#paths">
          Skip experience <ArrowRight size={15} />
        </a>
      </div>
    </>,
    <>
      <span className="folio">Anatomical study</span>
      <h2>
        Inside the <em>heart.</em>
      </h2>
      <p>Follow the surface vessels into an illustrated journey through patient information.</p>
      <div className="choices">
        {anatomy.map(([label], i) => (
          <button
            key={label}
            aria-pressed={spot === i}
            onClick={() => {
              focus.current = i
              setSpot(i)
            }}
          >
            {t(label)}
          </button>
        ))}
      </div>
      <p className="aside-note" aria-live="polite">
        {anatomy[spot][1]}
      </p>
    </>,
    <>
      <span className="folio">From flow to intake</span>
      <h2>
        A patient <em>arrives.</em>
      </h2>
      <p>
        Start with the main complaint and vital signs.
      </p>
      <dl className="sample">
        <dt>Fictional intake</dt>
        <dd>Fever since yesterday</dd>
        <dt>{t("Vital signs")}</dt>
        <dd>Awaiting measurement</dd>
        <dt>{t("Medical history")}</dt>
        <dd>Awaiting nurse review</dd>
      </dl>
    </>,
    <>
      <span className="folio">Multilingual intake · fictional example</span>
      <h2>
        In their <em>own words.</em>
      </h2>
      <div className="choices">
        {examples.map(([label, lang], i) => (
          <button
            lang={lang}
            key={lang}
            aria-pressed={language === i}
            onClick={() => {
              setLanguage(i)
              setConfirmed(false)
            }}
          >
            {t(label)}
          </button>
        ))}
      </div>
      <blockquote lang={examples[language][1]}>“{examples[language][2]}”</blockquote>
      <dl className="sample">
        <dt>Reported</dt>
        <dd>Fever</dd>
        <dt>{t('Denied')}</dt>
        <dd>Cough</dd>
        <dt>{t("Uncertain")}</dt>
        <dd>Headache · ask patient</dd>
      </dl>
      <button className="journey-btn" disabled={confirmed} onClick={() => setConfirmed(true)}>
        {confirmed ? 'Example reviewed' : 'Confirm example review'}
      </button>
    </>,
    <>
      <span className="folio">Triage and safety</span>
      <h2>
        Two checks.
        <br />
        <em>One nurse decision.</em>
      </h2>
      <p>
        Check emergency signs first. A nurse reviews each suggestion and decides the priority and department.
      </p>
      <div className="choices" aria-label="Triage level">
        {Object.keys(levels).map((n) => (
          <button key={n} aria-pressed={+n === level} onClick={() => setLevel(+n)}>
            L{n}
          </button>
        ))}
      </div>
      <p className="aside-note" aria-live="polite">
        {t("Level")} {level} · {levels[String(level) as keyof typeof levels]}
      </p>
    </>,
    <>
      <span className="folio">{t("Hospital operations")}</span>
      <h2>
        Care is <em>connected.</em>
      </h2>
      <p>
        Patients check in. Nurses review urgency and direct visits to departments. Staff track
        consultations, and management follows aggregate activity.
      </p>
      <details>
        <summary>Compare queue ordering</summary>
        <div className="choices">
          {['Arrival order', 'Clinical priority'].map((name, i) => (
            <button key={name} aria-pressed={priority === !!i} onClick={() => setPriority(!!i)}>
              {name}
            </button>
          ))}
        </div>
        <ol>
          {(priority ? [1, 2, 0] : [0, 1, 2]).map((i) => (
            <li key={i}>
              {t("Patient")} {String.fromCharCode(65 + i)} · Level {[4, 1, 3][i]} · 09:0{i * 2}
            </li>
          ))}
        </ol>
      </details>
      <details>
        <summary>Preview the nurse workspace</summary>
        <div className="choices">
          {previews.map(([key, name], i) => (
            <button key={key} aria-pressed={preview === i} onClick={() => setPreview(i)}>
              {name}
            </button>
          ))}
        </div>
        <img
          loading="lazy"
          src={'/images/previews/' + previews[preview][0] + '.webp'}
          alt={previews[preview][1] + ' with fictional records'}
        />
      </details>
    </>,
    <>
      <span className="folio">OPD Triage Assistant</span>
      <h2>
        Choose <em>your path.</em>
      </h2>
      <div className="portal-paths">
        {paths.map(([label, to, desc], i) => (
          <Link
            to={to}
            key={to}
            onFocus={() => setPathFocus(i)}
            onBlur={() => setPathFocus(-1)}
            onPointerEnter={() => setPathFocus(i)}
            onPointerLeave={() => setPathFocus(-1)}
          >
            <strong>{t(label)}</strong>
            <span>{desc}</span>
            <ArrowUpRight size={20} />
          </Link>
        ))}
      </div>
      <p className="aside-note">
        Research only. Not clinically validated. Use fictional records.
      </p>
      <a className="repo" href="https://github.com/prudviraj12/OPD_triage">
        Team M1887 · Zenith 2K26 <ArrowUpRight size={14} />
      </a>
    </>,
  ]
  return (
    <div className="journey" ref={root}>
      <a href="#paths" className="skip-link">
        Skip experience
      </a>
      <header className="atlas-nav">
        <a href="#home" aria-label="OPD Triage home">
          <Brand />
        </a>
        <nav
          aria-label="Product navigation"
          className={menu ? 'open' : ''}
          onClick={() => setMenu(false)}
        >
          {links}
          <LanguagePicker />
        </nav>
        <Launch />
        <button
          className="mobile-toggle"
          aria-label={menu ? 'Close menu' : 'Open menu'}
          aria-expanded={menu}
          onClick={() => setMenu(!menu)}
        >
          {menu ? <X /> : <Menu />}
        </button>
      </header>
      <div className="world" aria-hidden="true">
        <div className="specimen">
          <div className="plate-rings" />
          <div className="specimen-shadow" />
          <img className="heart-still" alt="" src="/images/anatomy.webp" />
          {!reduced && (
            <Suspense fallback={null}>
              <HeartScene timeline={timeline} focus={focus} />
            </Suspense>
          )}
        </div>
        <CareAtlas timeline={timeline} reduced={reduced} pathFocus={pathFocus} level={level} />
        <div className="figure-id">
          FIG. {String(chapter + 1).padStart(2, '0')} <span>/</span>{' '}
          {
            [
              'Cardiac anatomy',
              'Surface study',
              'Intake stream',
              'Complaint record',
              'Review pathways',
              'Care network',
              'Hospital pathways',
            ][chapter]
          }
        </div>
      </div>
      {chapter === 1 && (
        <div className="anatomy-points" aria-label="Anatomy points">
          {anatomy.map(([label], i) => (
            <button
              key={label}
              aria-label={'Explore ' + label.toLowerCase()}
              aria-pressed={spot === i}
              onClick={() => {
                focus.current = i
                setSpot(i)
              }}
            >
              {i + 1}
            </button>
          ))}
        </div>
      )}
      <main>
        {texts.map((content, index) => (
          <section key={ids[index]} id={ids[index]} data-chapter={index} className="scene-chapter">
            <div className="chapter-copy">{content}</div>
          </section>
        ))}
      </main>
      <footer className="journey-rail">
        <a href={'#' + ids[Math.min(6, chapter + 1)]}>
          <ArrowDown size={14} /> {chapter < 6 ? 'Scroll to explore' : 'Choose your path'}
        </a>
        <div aria-label="Story chapters">
          {ids.map((id, i) => (
            <a
              key={id}
              href={'#' + id}
              aria-current={chapter === i ? 'step' : undefined}
              aria-label={chapters[i]}
            >
              <i />
            </a>
          ))}
        </div>
        <span>{String(chapter + 1).padStart(2, '0')} / 07</span>
      </footer>
    </div>
  )
}
