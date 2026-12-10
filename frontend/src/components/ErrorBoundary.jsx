import { Component } from "react";

export default class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { error: null };
  }

  static getDerivedStateFromError(error) {
    return { error };
  }

  componentDidCatch(error, info) {
    // Keep the console trace for debugging without crashing the whole app.
    console.error("LingoSphere crashed:", error, info);
  }

  render() {
    if (this.state.error) {
      return (
        <div className="center-screen">
          <div className="panel" style={{ maxWidth: 460, textAlign: "center" }}>
            <h1>Something broke</h1>
            <p className="muted">
              {this.state.error.message || "An unexpected error occurred."}
            </p>
            <div className="row gap10 center-row">
              <button className="primary-btn" onClick={() => window.location.reload()}>Reload</button>
              <button
                className="ghost-btn"
                onClick={() => {
                  this.setState({ error: null });
                  window.location.assign("/");
                }}
              >
                Go home
              </button>
            </div>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}
