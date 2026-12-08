export const errorMessage=(code)=>({
 submission_not_found:'Work not found.',run_not_found:'Analysis not found.',review_not_found:'Review not found.',
 run_submission_mismatch:'This analysis belongs to another submission.',stale_revision:'A newer saved version exists. Reload it before saving.',
 already_finalized:'This review is already finalized.',idempotency_conflict:'This request conflicts with an earlier action. Reload the current state.',
 legacy_read_only:'This historical record is read-only. Start a new review.',invalid_criteria:'Scores must match the assignment criteria.',
 incomplete_scores:'Assign a score to every required criterion.',human_feedback_required:'Write your own feedback and confirm authorship.',
 correction_reason_required:'Explain each change to a suggested score.',reference_locked:'Reference grades are unavailable before finalization.',
 model_unavailable:'Automatic grading is unavailable. Review the work manually.',model_busy:'Grading is busy. Try again shortly or review manually.',
 storage_unavailable:'Saving is unavailable. Keep this page open and retry.',validation_error:'Check the required fields and use whole-number scores from 1 to 4.',
 request_validation_error:'Check the required fields and use whole-number scores from 1 to 4.'
}[code]??'The request could not be completed. Check your input and the saved state, then retry.');
