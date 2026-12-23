import type { Source } from '../types'

export default function Sources({ sources }: { sources: Source[] }) {
  return (
    <div className="sources">
      <div className="label">参考来源</div>
      {sources.map((s) => (
        <a key={s.url} href={s.url} target="_blank" rel="noreferrer noopener">
          {s.title || s.url}
        </a>
      ))}
    </div>
  )
}
