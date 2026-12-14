export const metadata = { title: "Terms · Tele Dev" };

export default function Terms() {
  return (
    <article className="card prose" style={{ maxWidth: 720, margin: "0 auto" }}>
      <h1>Terms</h1>
      <p className="muted small">Short, plain-language terms. Have them reviewed by a lawyer before you rely on them.</p>
      <h2>Using Tele Dev</h2>
      <ul>
        <li>You&apos;re responsible for what you post. Keep it honest, relevant and respectful.</li>
        <li>No harassment, spam, scams, or content you don&apos;t have the right to share.</li>
        <li>Don&apos;t scrape the site or try to break it.</li>
      </ul>
      <h2>Moderation</h2>
      <p>Anyone can report content. Admins may remove content or suspend accounts that break these rules.</p>
      <h2>Feed content</h2>
      <p>Feed items belong to their original authors and channels. We show short excerpts with a link to the source. Owners can ask for removal through the <a href="/feedback">feedback page</a>.</p>
      <h2>No guarantees</h2>
      <p>Tele Dev is provided as is. We can&apos;t promise that listings are accurate. Check opportunities with the source before you act.</p>
    </article>
  );
}
