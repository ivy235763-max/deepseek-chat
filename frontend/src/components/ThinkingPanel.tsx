export default function ThinkingPanel({ text, streaming }: { text: string; streaming: boolean }) {
  return (
    <details className="thinking" open={streaming}>
      <summary>
        深度思考{streaming ? '中' : ''}…（{text.length} 字）
      </summary>
      <pre>{text}</pre>
    </details>
  )
}
