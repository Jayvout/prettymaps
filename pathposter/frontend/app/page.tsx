import { apiClient } from "@/lib/api";

const ERROR_MESSAGES: Record<string, string> = {
  strava_not_configured:
    "Strava API keys missing. Set STRAVA_CLIENT_ID and STRAVA_CLIENT_SECRET in pathposter/.env, then run: docker compose restart api",
  invalid_oauth_state:
    "OAuth session expired (API may have restarted). Click Sign in again. If it keeps failing, disable browser userscripts for localhost.",
  strava_token_exchange_failed:
    "Strava authorization failed. Check redirect URI matches http://localhost:3000/api/auth/strava/callback in your Strava app settings.",
};

export default async function HomePage({
  searchParams,
}: {
  searchParams: Promise<{ error?: string }>;
}) {
  const { error } = await searchParams;
  const errorMessage = error ? ERROR_MESSAGES[error] || `Sign-in error: ${error}` : null;

  return (
    <main className="container">
      <h1>PathPoster</h1>
      <p>Turn a Strava activity into a PrettyMaps-style poster.</p>
      <p className="status">MVP: preview PNG export. HD + Stripe coming later.</p>

      {errorMessage && <p className="error">{errorMessage}</p>}

      <a className="btn" href={apiClient.stravaLoginUrl()}>
        Sign in with Strava
      </a>

    </main>
  );
}
