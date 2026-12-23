import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import Markdown from './Markdown'

describe('Markdown', () => {
  it('renders an unclosed code fence without crashing mid-stream', () => {
    render(<Markdown text={'解释一下：\n```python\nprint("hi")'} />)
    expect(screen.getByText(/print/)).toBeTruthy()
  })

  it('renders a completed fenced block as a code element', () => {
    const { container } = render(<Markdown text={'```js\nconst a = 1\n```'} />)
    expect(container.querySelector('pre code')).toBeTruthy()
  })

  it('renders gfm tables', () => {
    const { container } = render(<Markdown text={'| a | b |\n| - | - |\n| 1 | 2 |'} />)
    expect(container.querySelector('table')).toBeTruthy()
  })
})
