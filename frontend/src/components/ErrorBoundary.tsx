import { Component, type ErrorInfo, type ReactNode } from "react";
import { AlertCircleIcon } from "./Graphics";

interface ErrorBoundaryProps {
  children: ReactNode;
  title?: string;
  onReset?: () => void;
}

interface ErrorBoundaryState {
  hasError: boolean;
  message: string;
}

export class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  state: ErrorBoundaryState = { hasError: false, message: "" };

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return {
      hasError: true,
      message: error?.message || "An unexpected rendering error occurred.",
    };
  }

  componentDidCatch(_error: Error, _info: ErrorInfo): void {
    // Keep error handling local without external telemetry.
  }

  private handleReset = () => {
    this.setState({ hasError: false, message: "" });
    this.props.onReset?.();
  };

  render() {
    if (this.state.hasError) {
      return (
        <section className="panel state-card" role="alert">
          <div className="alert-banner alert-error" style={{ width: "100%", textAlign: "left" }}>
            <AlertCircleIcon />
            <div>
              <strong>{this.props.title ?? "Something went wrong."}</strong>{" "}
              {this.state.message}
            </div>
          </div>
          <button type="button" className="btn btn-primary" onClick={this.handleReset}>
            Reset view
          </button>
        </section>
      );
    }
    return this.props.children;
  }
}
