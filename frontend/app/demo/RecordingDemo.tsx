"use client";

import { useEffect, useMemo, useState } from "react";
import { Pause, Play, RotateCcw, SkipForward } from "lucide-react";
import { BonsaiApp } from "@/components/bonsai/BonsaiApp";
import { RecordedDebates } from "@/components/bonsai/FlavorPanel";
import { searchPolicyName } from "@/components/bonsai/searchPolicyLabels";
import { frameAt, type Recording } from "./recording";

const featuredId = "node_235acab0682c40bbb3e7c94bf68ce6ce";

export function RecordingDemo({ recordings, setupUrl }: { recordings: Recording[]; setupUrl?: string }) {
  const [index, setIndex] = useState(0);
  return <Player key={index} {...{ recordings, index, setIndex, setupUrl }} />;
}

function Player({ recordings, index, setIndex, setupUrl }: {
  recordings: Recording[]; index: number; setIndex: (index: number) => void;
  setupUrl?: string;
}) {
  const recording = recordings[index];
  const end = recording.experiment.trace.length;
  const [step, setStep] = useState(end);
  const [playing, setPlaying] = useState(false);
  const [restart, setRestart] = useState(0);
  const frame = useMemo(() => frameAt(recording, step), [recording, step]);
  useEffect(() => {
    if (!playing || step >= end) return;
    const timer = window.setTimeout(() => {
      setStep(step + 1);
      if (step + 1 === end) setPlaying(false);
    }, 4_000);
    return () => window.clearTimeout(timer);
  }, [playing, step, end]);

  const label = step === end ? "Replay experiment" : playing ? "Pause replay" : "Resume replay";
  const Icon = step === end ? RotateCcw : playing ? Pause : Play;
  const controls = <div className="flex flex-wrap items-center gap-3 border-b p-3 text-sm">
    <select aria-label="Recorded experiment" className="max-w-full rounded border p-2" value={index}
      onChange={event => setIndex(Number(event.target.value))}>
      {recordings.map(({ experiment }, i) => <option key={experiment.experiment_id} value={i}>
        {searchPolicyName(experiment.policy)} · {experiment.generated_node_count} nodes
      </option>)}
    </select>
    <p className="min-w-48 flex-1">{recording.experiment.seed_thesis}</p>
    {setupUrl && <a className="text-muted underline underline-offset-2 hover:text-ink" href={setupUrl}>Run Bonsai locally</a>}
    <button type="button" className="flex items-center gap-2 rounded border px-3 py-2" onClick={() => {
      if (step === end) { setRestart(n => n + 1); setStep(0); }
      setPlaying(!playing);
    }}><Icon size={15} />{label}</button>
    {step < end && <button type="button" aria-label="Show completed tree" title="Show completed tree"
      className="rounded border p-2" onClick={() => { setStep(end); setPlaying(false); }}><SkipForward size={16} /></button>}
  </div>;
  return <RecordedDebates.Provider value={recording.debates}>
    <div data-replay-paused={!playing && step < end}>
    <BonsaiApp key={restart} replay={{ ...frame, controls,
      playbackLabel: step === end ? undefined : playing ? "Replaying" : "Paused",
      initialNodeId: index === 0 && !restart ? featuredId : recording.tree.root_node_id,
    }} />
    </div>
  </RecordedDebates.Provider>;
}
