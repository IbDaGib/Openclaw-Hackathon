/**
 * Vision Analysis Pipeline
 *
 * Image → Claude Vision API → Structured Triage JSON
 *
 * Output schema:
 * {
 *   emergency_type: string,
 *   severity: 1-5,
 *   description: string,
 *   visible_injuries: string[],
 *   people_count: number,
 *   hazards: string[],
 *   caller_situation: "hiding"|"in_danger"|"bystander"|"in_shock"|"normal",
 *   confidence: 0-1,
 *   recommended_services: ("police"|"fire"|"ems")[],
 *   needs_human_review: boolean
 * }
 */

// TODO: Task 2 — Vision analysis pipeline
// - Accept image buffer/URL
// - Send to Claude vision with emergency triage prompt
// - Parse structured JSON response
// - Validate and return

module.exports = {};
