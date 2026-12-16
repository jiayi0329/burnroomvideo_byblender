import type { JobReport } from './report'

// Export only the fields from the validated report, never a local draft or a fabricated engine snapshot.
export function configurationEvidence(report: JobReport) {
  return {
    schema_version: 1,
    scope: 'report_configuration_summary_not_engine_snapshot',
    source: 'validated_job_report',
    identity: report.identity,
    configuration: report.configuration,
    full_engine_snapshot: false,
  }
}
