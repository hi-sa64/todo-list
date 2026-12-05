export function PageHeader({
  title,
  description,
}: {
  title: string;
  description?: string;
}) {
  return (
    <header className="mb-8">
      <h1 className="font-display text-[2rem] leading-tight text-ink sm:text-4xl">{title}</h1>
      {description ? (
        <p className="mt-3 max-w-xl text-sm leading-7 text-muted">{description}</p>
      ) : null}
    </header>
  );
}
