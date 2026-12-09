// Freesewing integration: parametric pattern drafting (open source, MIT).
import { Brian } from "@freesewing/brian";

export const DEFAULT_MEASUREMENTS = {
  biceps: 330, chest: 1000, head: 560, hpsToBust: 280,
  hpsToWaistBack: 450, neck: 380, shoulderSlope: 50,
  shoulderToElbow: 340, shoulderToShoulder: 430, shoulderToWrist: 600,
  waistToArmpit: 210, waistToHips: 200, wrist: 170,
};

export function draftBrian(measurements = DEFAULT_MEASUREMENTS): string {
  const brian = new Brian({ measurements });
  brian.draft();
  return brian.render();
}
