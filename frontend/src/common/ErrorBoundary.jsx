import React from 'react'

const IS_DEV = Boolean(import.meta.env?.DEV)

// @feature F6.1  ErrorBoundary — catches uncaught render errors in shell and route boundaries
// @tests   tools/tests/test_ui_revision.py
// @demo    make demo F=F6.1
export class ErrorBoundary extends React.Component {
  /**
   * Catches uncaught render errors in child component trees, logs them via console.error,
   * and displays a diagnostic boundary card (with stack in dev, friendly copy in prod) plus a Reload action.
   *
   * @param {object} props - Component props ({ children, scope, title }).
   * @returns {JSX.Element} Child tree or fallback error panel.
   *
   * Example:
   *   <ErrorBoundary scope="route"><MainRoute /></ErrorBoundary>
   */
  constructor(props) {
    super(props)
    this.state = { error: null, componentStack: '' }
    this.handleReload = this.handleReload.bind(this)
  }

  static getDerivedStateFromError(error) {
    return { error }
  }

  componentDidCatch(error, errorInfo) {
    const stack = errorInfo?.componentStack || ''
    this.setState({ componentStack: stack })
    console.error('[ErrorBoundary]', error, stack)
  }

  handleReload() {
    this.setState({ error: null, componentStack: '' })
    if (typeof window !== 'undefined') {
      window.location.reload()
    }
  }

  render() {
    const { error, componentStack } = this.state
    if (!error) {
      return this.props.children
    }

    const message = error?.message || String(error)
    return (
      <div
        role="alert"
        data-testid={`error-boundary-${this.props.scope || 'app'}`}
        className="p-6 m-4 rounded-[8px] border border-[var(--status-danger-border)] bg-[var(--status-danger-bg)] text-[var(--ink-primary)]"
      >
        <div className="flex items-center justify-between gap-4 mb-2">
          <h2 className="text-[15px] font-semibold text-[var(--status-danger-fg)]">
            {this.props.title || 'An unexpected rendering error occurred.'}
          </h2>
          <button
            type="button"
            onClick={this.handleReload}
            className="h-8 px-3 rounded-[6px] text-[12px] font-medium bg-[var(--raised)] border border-[var(--hairline)] text-[var(--ink-primary)] hover:bg-[var(--hover-wash)] cursor-pointer"
          >
            Reload
          </button>
        </div>
        {IS_DEV ? (
          <div className="mt-2 space-y-2">
            <p className="text-[12.5px] font-mono text-[var(--status-danger-fg)] break-words">
              {message}
            </p>
            {componentStack && (
              <pre className="p-3 rounded-[6px] bg-[var(--sunken)] border border-[var(--hairline)] text-[11px] font-mono text-[var(--ink-secondary)] overflow-x-auto max-h-[240px]">
                {componentStack.trim()}
              </pre>
            )}
          </div>
        ) : (
          <p className="text-[13px] text-[var(--ink-secondary)]">
            Please reload the page to continue.
          </p>
        )}
      </div>
    )
  }
}

export default ErrorBoundary
