export function MethodologyNote({ title = "Methodology Note", children }) {
  return (
    <section className="methodology-note">
      <h2>{title}</h2>
      <div>{children}</div>
    </section>
  );
}
