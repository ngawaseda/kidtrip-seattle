-- Apply on existing Render DBs that already have venue_label from the Week 1 schema.
-- Safe to re-run.

ALTER TABLE venue_label DROP CONSTRAINT IF EXISTS venue_label_label_type_check;
ALTER TABLE venue_label ADD CONSTRAINT venue_label_label_type_check
  CHECK (label_type IN (
    'theme', 'age_group', 'exposure', 'seasonality',
    'accessibility', 'adult_only'));

ALTER TABLE venue_label DROP CONSTRAINT IF EXISTS venue_label_origin_check;
ALTER TABLE venue_label ADD CONSTRAINT venue_label_origin_check
  CHECK (origin IN ('list', 'classifier', 'annotator', 'misc', 'category_default'));
