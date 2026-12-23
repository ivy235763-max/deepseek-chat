type Props = {
  value: string
  onChange: (v: string) => void
  onSend: () => void
  onStop: () => void
  streaming: boolean
  thinking: boolean
  onThinking: (v: boolean) => void
  webSearch: boolean
  onWebSearch: (v: boolean) => void
  model: string
  onModel: (m: string) => void
}

export default function Composer({
  value,
  onChange,
  onSend,
  onStop,
  streaming,
  thinking,
  onThinking,
  webSearch,
  onWebSearch,
  model,
  onModel,
}: Props) {
  function onKeyDown(e: React.KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault()
      onSend()
    }
  }

  return (
    <div className="composer">
      <div className="composer-tools">
        <label className={`toggle ${thinking ? 'on' : ''}`}>
          <input type="checkbox" checked={thinking} onChange={(e) => onThinking(e.target.checked)} />
          深度思考
        </label>
        <label className={`toggle ${webSearch ? 'on' : ''}`}>
          <input type="checkbox" checked={webSearch} onChange={(e) => onWebSearch(e.target.checked)} />
          联网搜索
        </label>
        <select value={model} onChange={(e) => onModel(e.target.value)}>
          <option value="deepseek-flash">Flash</option>
          <option value="deepseek-v4-pro">V4 Pro</option>
        </select>
      </div>
      <div className="composer-row">
        <textarea
          value={value}
          placeholder="输入消息，Enter 发送，Shift+Enter 换行"
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={onKeyDown}
          rows={1}
        />
        {streaming ? (
          <button className="send" onClick={onStop}>停止</button>
        ) : (
          <button className="send" onClick={onSend} disabled={!value.trim()}>发送</button>
        )}
      </div>
    </div>
  )
}
