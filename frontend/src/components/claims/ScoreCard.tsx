import { Card } from "../ui/Card";

interface ScoreCardProps {
  label: string;
  value: string;
  help?: string;
  note?: string;
  model?: string;
  isEmpty?: boolean;
  emphasis?: boolean;
}

export function ScoreCard({
  label,
  value,
  help,
  note,
  model,
  isEmpty = false,
  emphasis = false,
}: ScoreCardProps) {
  const description = note ?? help ?? "";

  return (
    <Card
      className={`score-card ${emphasis ? "score-card--emphasis" : ""} ${
        isEmpty ? "score-card--empty" : ""
      }`.trim()}
    >
      <div className="score-card__head">
        <code className="score-card__label">{label}</code>
        {model ? <span className="score-card__model">{model}</span> : null}
      </div>
      <p className="score-card__value">{value}</p>
      {description ? <p className="score-card__help">{description}</p> : null}
    </Card>
  );
}
