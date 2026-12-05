import { CORE_PHILOSOPHY, PROBLEM_STATEMENTS } from '../data/prdContent'

export default function ProductOverview({ onStartJourney }) {
  return (
    <section id="overview" className="border-b border-stone-200 bg-white py-14 sm:py-20">
      <div className="mx-auto max-w-6xl px-4 sm:px-6">
        {/* Hero / Proposed Solution & Vision */}
        <div className="grid gap-10 lg:grid-cols-12 lg:items-center">
          <div className="lg:col-span-7">
            <div className="inline-flex items-center gap-2 rounded-full border border-indigo-200 bg-indigo-50 px-3 py-1 text-xs font-semibold text-indigo-700">
              <span className="h-1.5 w-1.5 rounded-full bg-indigo-600" />
              PRD v1.0 • Levels 1–3 Foundation
            </div>
            <h1 className="mt-4 text-3xl font-bold tracking-tight text-stone-900 sm:text-5xl sm:leading-[1.12]">
              Turn any university syllabus into your{' '}
              <span className="text-indigo-600">personalized digital textbook</span>.
            </h1>
            <p className="mt-5 max-w-2xl text-base leading-relaxed text-stone-600 sm:text-lg">
              Notebook transforms an uploaded syllabus PDF into structured, understandable,
              examination-oriented learning material—organized cleanly by subject, unit,
              and topic so you learn faster without sacrificing conceptual clarity.
            </p>

            <div className="mt-7 flex flex-wrap items-center gap-3">
              <button
                type="button"
                onClick={onStartJourney}
                className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-700"
              >
                Create Notebook &amp; Upload Syllabus
                <svg
                  className="h-4 w-4"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  aria-hidden="true"
                >
                  <path d="M5 12h14" />
                  <path d="m12 5 7 7-7 7" />
                </svg>
              </button>
              <a
                href="#users"
                className="inline-flex items-center rounded-xl border border-stone-300 bg-white px-5 py-3 text-sm font-semibold text-stone-700 transition hover:border-stone-400 hover:bg-stone-50"
              >
                Explore Target Users
              </a>
            </div>
          </div>

          {/* 1.2 Proposed Solution snapshot card */}
          <div className="lg:col-span-5">
            <div className="rounded-2xl border border-stone-200 bg-stone-50 p-6 shadow-sm">
              <div className="flex items-center justify-between border-b border-stone-200 pb-3">
                <span className="text-xs font-semibold uppercase tracking-wider text-stone-500">
                  1.2 Proposed Solution
                </span>
                <span className="rounded-md bg-emerald-100 px-2 py-0.5 text-[11px] font-semibold text-emerald-800">
                  Syllabus-First
                </span>
              </div>
              <p className="mt-4 text-sm leading-relaxed text-stone-700">
                Upload your syllabus in PDF or supported document formats. Notebook extracts{' '}
                <span className="font-semibold text-stone-900">subjects, units, and topics</span>{' '}
                and structures every topic with:
              </p>
              <ul className="mt-4 grid grid-cols-2 gap-2.5 text-xs font-medium text-stone-700">
                {[
                  'Clear explanations',
                  'Step-by-step examples',
                  'Technical diagrams',
                  'PYQs & practice sets',
                  'Important exam points',
                  'Quick revision summaries',
                ].map((item) => (
                  <li
                    key={item}
                    className="flex items-center gap-2 rounded-lg border border-stone-200 bg-white px-3 py-2"
                  >
                    <span className="h-1.5 w-1.5 shrink-0 rounded-full bg-indigo-600" />
                    <span>{item}</span>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </div>

        {/* 1.1 Problem Statement */}
        <div className="mt-16">
          <div className="flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-indigo-600">
                1.1 Problem Statement
              </p>
              <h2 className="mt-1 text-2xl font-bold tracking-tight text-stone-900">
                Why exam preparation feels fragmented today
              </h2>
            </div>
            <p className="text-sm text-stone-500">
              Six core student pain points Notebook is designed to eliminate
            </p>
          </div>

          <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {PROBLEM_STATEMENTS.map((problem, index) => (
              <div
                key={problem.id}
                className="rounded-xl border border-stone-200 bg-stone-50/70 p-5 transition hover:border-stone-300 hover:bg-white"
              >
                <div className="flex items-center justify-between">
                  <span className="font-mono text-xs font-semibold text-stone-400">
                    0{index + 1}
                  </span>
                  <span className="h-2 w-2 rounded-full bg-amber-500/80" />
                </div>
                <h3 className="mt-3 text-base font-semibold text-stone-900">
                  {problem.title}
                </h3>
                <p className="mt-1.5 text-sm leading-relaxed text-stone-600">
                  {problem.detail}
                </p>
              </div>
            ))}
          </div>
        </div>

        {/* 1.3 Product Vision & Core Philosophy */}
        <div className="mt-16 rounded-2xl border border-stone-200 bg-stone-900 p-6 text-white sm:p-8">
          <div className="flex flex-col gap-2 md:flex-row md:items-end md:justify-between">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-indigo-300">
                1.3 Product Vision &amp; Core Philosophy
              </p>
              <h2 className="mt-1 text-2xl font-bold tracking-tight">
                A personalized digital textbook built on four principles
              </h2>
            </div>
            <p className="text-xs font-medium text-stone-400">
              Faster learning without sacrificing depth
            </p>
          </div>

          <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {CORE_PHILOSOPHY.map((pillar) => (
              <div
                key={pillar.number}
                className="rounded-xl border border-stone-800 bg-stone-800/60 p-4"
              >
                <span className="font-mono text-xs font-semibold text-indigo-300">
                  {pillar.number}
                </span>
                <h3 className="mt-2 text-sm font-semibold leading-snug text-white">
                  {pillar.title}
                </h3>
                <p className="mt-2 text-xs leading-relaxed text-stone-300">
                  {pillar.description}
                </p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  )
}
