import type { VideoTrack } from "../types";

/** Position of a track at a frame: key boxes are kept until the next one. */
export function boxAt(track: VideoTrack, frame: number): [number, number, number, number] | null {
  if (frame < track.first_frame || frame > track.last_frame) return null;
  let current = track.boxes[0];
  for (const key of track.boxes) if (key[0] <= frame) current = key;
  return current ? [current[1], current[2], current[3], current[4]] : null;
}
