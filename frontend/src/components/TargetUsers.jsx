import { TARGET_USERS } from '../data/prdContent'

export default function TargetUsers({ selectedPresetTrack, onSelectPersona }) {
  return (
    <section id="users" className="border-b border-stone-200 bg-stone-50 py-14 sm:py-20">
      <div className="mx-auto max-w-6xl px-4 sm:px-6">
        <div className="max-w-2xl">
          <p className="text-xs font-semibold uppercase tracking-wider text-indigo-600">
            2. Target Users
          </p>
          <h2 className="mt-1 text-2xl font-bold tracking-tight text-stone-900 sm:text-3xl">
            Designed for university learners &amp; focused exam preparation
          </h2>
          <p className="mt-2 text-sm leading-relaxed text-stone-600 sm:text-base">
            Select a learner profile to pre-fill your notebook setup in Step 2 below.
          </p>
        </div>

        <div className="mt-8 grid gap-6 md:grid-cols-2">
          {TARGET_USERS.map((group) => {
            const isSelected = selectedPresetTrack === group.presetTrack
            const isPrimary = group.tier === 'Primary Users'

            return (
              <article
                key={group.tier}
                className={`flex flex-col justify-between rounded-2xl border bg-white p-6 shadow-xs transition ${
                  isSelected
                    ? 'border-indigo-500 ring-2 ring-indigo-500/15'
                    : 'border-stone-200 hover:border-stone-300'
                }`}
              >
                <div>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-xs font-semibold uppercase tracking-wider text-stone-500">
                      {group.tier}
                    </span>
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                        isPrimary
                          ? 'bg-indigo-50 text-indigo-700'
                          : 'bg-stone-100 text-stone-700'
                      }`}
                    >
                      {group.badge}
                    </span>
                  </div>

                  <h3 className="mt-3 text-xl font-bold text-stone-900">{group.title}</h3>
                  <p className="mt-1.5 text-sm text-stone-600">{group.description}</p>

                  <ul className="mt-5 space-y-2.5">
                    {group.points.map((point) => (
                      <li
                        key={point}
                        className="flex items-start gap-2.5 text-sm text-stone-700"
                      >
                        <svg
                          className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600"
                          viewBox="0 0 24 24"
                          fill="none"
                          stroke="currentColor"
                          strokeWidth="2.5"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                          aria-hidden="true"
                        >
                          <path d="M20 6 9 17l-5-5" />
                        </svg>
                        <span>{point}</span>
                      </li>
                    ))}
                  </ul>
                </div>

                <div className="mt-6 border-t border-stone-100 pt-4">
                  <button
                    type="button"
                    onClick={() => onSelectPersona(group)}
                    className={`inline-flex w-full items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold transition ${
                      isSelected
                        ? 'bg-indigo-600 text-white'
                        : 'border border-stone-300 bg-stone-50 text-stone-800 hover:bg-stone-100'
                    }`}
                  >
                    {isSelected ? 'Selected for Notebook Setup' : `Start as ${group.title}`}
                  </button>
                </div>
              </article>
            )
          })}
        </div>
      </div>
    </section>
  )
}
