import { Component } from "react";
import * as Sentry from "@sentry/react";

export default class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, errorMessage: "" };
  }

  static getDerivedStateFromError(error) {
    return {
      hasError: true,
      errorMessage: error?.message || "An unexpected interface error occurred.",
    };
  }

  componentDidCatch(error, errorInfo) {
    if ((import.meta.env.VITE_SENTRY_DSN || "").trim()) {
      Sentry.captureException(error, { extra: errorInfo });
    }
  }

  render() {
    if (this.state.hasError) {
      return (
        <section className="panel ui-error-boundary" role="alert">
          <p className="eyebrow">WORKSPACE RECOVERY</p>
          <h2>Something went wrong rendering this view</h2>
          <p className="muted" style={{ margin: "8px 0 16px" }}>
            {this.state.errorMessage}
          </p>
          <button
            type="button"
            className="primary-button"
            onClick={() => this.setState({ hasError: false, errorMessage: "" })}
          >
            Reload view
          </button>
        </section>
      );
    }
    return this.props.children;
  }
}
