export const metadata = { title: "Privacy · Tele Dev" };

export default function Privacy() {
  return (
    <article className="card prose" style={{ maxWidth: 720, margin: "0 auto" }}>
      <h1>Privacy</h1>
      <p className="muted small">Plain-language summary of how Tele Dev handles your data. Have it reviewed by a lawyer before you rely on it.</p>
      <h2>What we collect</h2>
      <ul>
        <li>Your email, username and a hashed password (we never store the password itself).</li>
        <li>What you choose to add: profile details, projects, posts, comments, follows and saved items.</li>
        <li>If you sign in with Telegram: your Telegram ID, username and name, as Telegram shares them.</li>
        <li>A session cookie that keeps you signed in. We don&apos;t use advertising trackers.</li>
      </ul>
      <h2>What others can see</h2>
      <p>You control each profile section. Hidden sections stay private, and you can preview your page as a visitor or member. Your email is never shown publicly. Your CV is private unless you download it yourself.</p>
      <h2>Content from Telegram channels</h2>
      <p>The feed shows posts from channels the Tele Dev team has permission to read. Each item links back to its source. We don&apos;t read private chats or direct messages.</p>
      <h2>Your choices</h2>
      <ul>
        <li>Edit or hide profile information at any time in Settings.</li>
        <li>Delete your account in Settings. Your personal details are removed and your name is cleared from past posts.</li>
        <li>Questions or requests: use the <a href="/feedback">feedback page</a>.</li>
      </ul>
    </article>
  );
}
