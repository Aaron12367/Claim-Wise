import { Card } from "../ui/Card";

interface ScoreCardProps {
  label: string;
  value: string;
  help: string;
  emphasis?: boolean;
}

export function ScoreCard({ label, value, help, emphasis = false }: ScoreCardProps) {
  return (
    <Card className={`score-card ${emphasis ? "score-card--emphasis" : ""}`.trim()}>
      <p className="score-card__label">{label}</p>
      <p className="score-card__value">{value}</p>
      <p className="score-card__help">{help}</p>
    </Card>
  );
}
