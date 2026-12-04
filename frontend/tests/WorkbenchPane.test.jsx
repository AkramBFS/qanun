import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { LocaleProvider } from '../src/i18n/LocaleProvider'
import { WorkbenchPane } from '../src/components/pane/WorkbenchPane'

describe('WorkbenchPane (F6.2)', () => {
  it('renders tabs, forwards clicks, and switches to empty states when no article is selected', () => {
    const onSelectTab = vi.fn()
    const onClose = vi.fn()

    render(
      <LocaleProvider defaultLocale="en">
        <WorkbenchPane
          open
          onClose={onClose}
          openTabs={['citation', 'timemachine', 'comparatif', 'preuve', 'source']}
          activeTabId="citation"
          onSelectTab={onSelectTab}
          onCloseTab={vi.fn()}
          article={null}
          turn={null}
        />
      </LocaleProvider>
    )

    expect(screen.getAllByText('No article selected').length).toBeGreaterThanOrEqual(1)
    fireEvent.click(screen.getAllByText('Time Machine')[0])
    expect(onSelectTab).toHaveBeenCalledWith('timemachine')
    fireEvent.click(screen.getAllByRole('button', { name: 'Close panel' })[0])
    expect(onClose).toHaveBeenCalledTimes(1)
  })

  it('keeps Article, Time Machine, Compare, and Proof tabs always reachable even if openTabs is empty', () => {
    const onSelectTab = vi.fn()
    render(
      <LocaleProvider defaultLocale="en">
        <WorkbenchPane
          open
          onClose={vi.fn()}
          openTabs={[]}
          activeTabId="citation"
          onSelectTab={onSelectTab}
          onCloseTab={vi.fn()}
          article={null}
          turn={null}
        />
      </LocaleProvider>
    )
    for (const label of ['Article', 'Time Machine', 'Compare', 'Proof']) {
      expect(screen.getAllByText(label).length).toBeGreaterThanOrEqual(1)
    }
    expect(screen.queryByRole('button', { name: /Close tab Article/i })).not.toBeInTheDocument()
  })
})
