// Prove Freesewing renders a real parametric pattern to SVG (Brian body block).
import { Brian } from '@freesewing/brian'

const measurements = {
  biceps: 330, chest: 1000, head: 560, hpsToBust: 280,
  hpsToWaistBack: 450, neck: 380, shoulderSlope: 50,
  shoulderToElbow: 340, shoulderToShoulder: 430, shoulderToWrist: 600,
  waistToArmpit: 210, waistToHips: 200, wrist: 170,
}

const brian = new Brian({ measurements })
brian.draft()
const svg = brian.render()

console.log('SVG length:', svg.length)
console.log('has <svg>:', svg.includes('<svg'))
console.log('has paths:', (svg.match(/<path/g) || []).length)
console.log('has text/labels:', (svg.match(/<text/g) || []).length)
console.log('head of svg:')
console.log(svg.slice(0, 500))
