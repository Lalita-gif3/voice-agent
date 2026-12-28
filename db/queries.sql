-- 1) Tomorrow's schedule, grouped by technician  (the query shown in the demo)
SELECT t.name                                         AS technician,
       to_char(lower(fs.slot_range), 'HH24:MI') || '-' ||
       to_char(upper(fs.slot_range), 'HH24:MI')       AS slot,
       c.name                                         AS customer,
       v.appliance_type,
       v.issue_summary,
       c.landmark,
       fs.source
FROM final_schedule fs
JOIN technicians t ON t.id = fs.technician_id
JOIN visits      v ON v.id = fs.visit_id
JOIN customers   c ON c.id = v.customer_id
WHERE fs.booking_status = 'confirmed'
  AND lower(fs.slot_range)::date = CURRENT_DATE + 1
ORDER BY t.name, lower(fs.slot_range);

-- 2) Free slots tomorrow (technician x slot with no confirmed booking)
SELECT t.name AS technician, s.code AS free_slot
FROM technicians t
CROSS JOIN time_slots s
WHERE t.active
  AND NOT EXISTS (
      SELECT 1 FROM final_schedule fs
      WHERE fs.technician_id = t.id
        AND fs.booking_status = 'confirmed'
        AND fs.slot_range && tsrange((CURRENT_DATE + 1) + s.start_time, (CURRENT_DATE + 1) + s.end_time))
ORDER BY s.code, t.name;

-- 3) Proof the database blocks double-booking. This INSERT must FAIL with:
--    ERROR: conflicting key value violates exclusion constraint "no_double_booking"
-- INSERT INTO final_schedule (visit_id, technician_id, slot_range)
-- VALUES (1, 1, tsrange((CURRENT_DATE + 1) + TIME '09:30', (CURRENT_DATE + 1) + TIME '10:30'));

-- 4) Every response saved for a call, including no-answer and wrong keys
SELECT visit_id, call_id, attempt_no, dtmf_key, call_status, raw_response, created_at
FROM call_responses
ORDER BY created_at;
