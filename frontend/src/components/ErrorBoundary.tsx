import { Component, type ErrorInfo, type ReactNode } from 'react';
type Props = {
    children: ReactNode;
};
type State = {
    hasError: boolean;
};
/** Prevents a React render exception from leaving a completely blank screen. */
export default class ErrorBoundary extends Component<Props, State> {
    state: State = { hasError: false };
    static getDerivedStateFromError(): State {
        return { hasError: true };
    }
    componentDidCatch(error: Error, details: ErrorInfo) {
        // Development-only diagnostics; do not expose stack traces to users.
        if (import.meta.env.DEV)
            console.error('Unexpected UI failure', error, details);
    }
    render() {
        if (this.state.hasError) {
            return <main role="alert" style={{ padding: 32 }}>
        <h1>Unable to display Atlas</h1>
        <p>The chat interface encountered an unexpected error. Reload to try again.</p>
        <button onClick={() => window.location.reload()}>Reload application</button>
      </main>;
        }
        return this.props.children;
    }
}
