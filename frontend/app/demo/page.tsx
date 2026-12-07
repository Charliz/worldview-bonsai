import { RecordingDemo } from "./RecordingDemo";
import { readRecording } from "./recording";
import consensus from "./recordings/consensus_first.json";
import breadth from "./recordings/breadth_first.json";
import tension from "./recordings/tension_first.json";
import greedy from "./recordings/greedy_tension.json";

export default function DemoPage() {
  const repository = process.env.GITHUB_REPOSITORY;
  return <RecordingDemo recordings={[consensus, breadth, tension, greedy].map(readRecording)}
    setupUrl={repository ? `https://github.com/${repository}#quickstart` : undefined} />;
}
