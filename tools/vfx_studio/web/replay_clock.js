// The first visible render frame can land part-way through an effect. Advancing
// the whole frame there steals its last frame and makes short warnings go dark.
export function playEffect(inst, ageSec, playing, scrubJump, releaseSec = null) {
  const seqs = inst.runtime.data.seqs || [];
  const birth = seqs.findIndex(s => /^birth/i.test(s.name));
  const stand = seqs.findIndex(s => /^stand/i.test(s.name));
  const lead = birth >= 0 && stand >= 0 ? (seqs[birth].duration || 180) : 0;
  const age = Math.max(0, ageSec * 1000);
  const death = releaseSec == null ? -1 : seqs.findIndex(s => /^death(?:\s|$)/i.test(s.name));
  const index = death >= 0 ? death : age < lead ? birth : stand >= 0 ? stand : birth >= 0 ? birth : 0;
  const changed = index !== inst.seqIndex;
  if (changed) inst.selectSequence(index, false);
  const seq = inst.currentSeq();
  const elapsed = death >= 0 ? Math.max(0, releaseSec * 1000) : age - (index === stand ? lead : 0);
  const duration = Math.max(1, seq.end - seq.start);
  inst.loop = death < 0 && index !== birth && !seq.nonLooping;
  const clock = seq.start + (inst.loop ? elapsed % duration : Math.min(duration, elapsed));
  const advance = elapsed - (changed ? 0 : inst.replayElapsed || 0);
  if (scrubJump || !playing || advance > 85 || advance < 0) {
    inst.seekTo(clock);
  } else {
    // Advance by recorded age, preserving the particle and ribbon history.
    inst.step(advance / 1000, true);
  }
  inst.replayElapsed = elapsed;
}

// DestroyEffect releases the game handle immediately. Render only the model's
// authored Death interval at its last transform, without extending Lua state,
// hit tests, telemetry, or the lifetime of the attached unit. Index by frame
// so scrubbing backwards produces the same pose as continuous playback.
export function releaseFrames(rec, runtimes) {
  const frames = rec.frames, dt = rec.dt || .025, releases = new Map();
  for (let i = 1; i < frames.length; ++i) {
    const live = new Set((frames[i].effects || []).map(e => e.id));
    for (const old of frames[i - 1].effects || []) {
      if (live.has(old.id)) continue;
      const seqs = runtimes.get(old.modelPath)?.data?.seqs || [];
      const seq = seqs.find(s => /^death(?:\s|$)/i.test(s.name));
      if (!seq || !(seq.end > seq.start)) continue;
      const speed = old.speed > 0 ? old.speed : 1;
      const start = i * dt, end = start + (seq.end - seq.start) / (1000 * speed);
      const fx = { ...old, releaseStart: start, releaseEnd: end, speed };
      for (let j = i; j < frames.length && j * dt < end; ++j) {
        if (!releases.has(j)) releases.set(j, []);
        releases.get(j).push(fx);
      }
    }
  }
  return releases;
}
