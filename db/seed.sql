-- Mock data only. Re-runnable: it wipes and reloads, and "tomorrow" is always CURRENT_DATE + 1.
-- Re-run any morning with:
--   docker compose exec postgres psql -U agent -d repair -f /db/seed.sql

TRUNCATE final_schedule, call_responses, waiting_list, visits, time_slots, technicians, customers
    RESTART IDENTITY CASCADE;

INSERT INTO time_slots (code, start_time, end_time) VALUES
    ('09:00-11:00', '09:00', '11:00'),
    ('11:00-13:00', '11:00', '13:00'),
    ('14:00-16:00', '14:00', '16:00'),
    ('16:00-18:00', '16:00', '18:00');

INSERT INTO technicians (name, skills, shift_start, shift_end) VALUES
    ('Ramesh Kumar',  '{AC,Fridge,Microwave}',               '09:00', '18:00'),
    ('Sunil Verma',   '{Washing Machine,Microwave,Fridge}',  '09:00', '18:00'),
    ('Imran Sheikh',  '{RO Purifier,Geyser,AC}',             '09:00', '18:00');

-- Customers 1-10 have visits tomorrow. Customers 11-14 are on the waiting list.
INSERT INTO customers (name, phone, address, landmark, language_pref) VALUES
    ('Aarti Sharma',     '+919000000001', 'B-12, Sector 18, Noida',          'Near Sector 18 metro gate 2', 'hinglish'),
    ('Rohan Mehta',      '+919000000002', '45, Andheri West, Mumbai',        'Opposite Apollo Pharmacy',    'en'),
    ('Priya Nair',       '+919000000003', '7, Indiranagar, Bengaluru',       'Behind Big Bazaar',           'en'),
    ('Vikram Singh',     '+919000000004', '22, Civil Lines, Jaipur',         'Mandir wali gali',            'hi'),
    ('Sunita Devi',      '+919000000005', '101, Boring Road, Patna',         'Blue building near HDFC Bank','hi'),
    ('Mohammed Faiz',    '+919000000006', '9, Banjara Hills, Hyderabad',     'Next to City Mall',           'hinglish'),
    ('Neha Gupta',       '+919000000007', '33, Model Town, Delhi',           'Near Shiv Mandir',            'hinglish'),
    ('Arjun Reddy',      '+919000000008', '18, Jubilee Hills, Hyderabad',    'Opposite petrol pump',        'en'),
    ('Kavita Joshi',     '+919000000009', '5, Kothrud, Pune',                'Near Karve statue',           'hinglish'),
    ('Deepak Yadav',     '+919000000010', '60, Gomti Nagar, Lucknow',        'Beside Axis Bank ATM',        'hi'),
    ('Sanjay Kulkarni',  '+919000000011', '14, Aundh, Pune',                 'Near Aundh garden',           'en'),
    ('Meera Iyer',       '+919000000012', '27, Adyar, Chennai',              'Opposite temple tank',        'en'),
    ('Rahul Bansal',     '+919000000013', '88, Rajouri Garden, Delhi',       'Near metro pillar 112',       'hinglish'),
    ('Anita Das',        '+919000000014', '3, Salt Lake, Kolkata',           'Behind City Centre',          'hinglish');

INSERT INTO visits (customer_id, appliance_type, issue_summary, scheduled_date, time_slot, status) VALUES
    (1,  'Fridge',          'Not cooling',               CURRENT_DATE + 1, '09:00-11:00', 'booked'),
    (2,  'AC',              'Not cooling',               CURRENT_DATE + 1, '09:00-11:00', 'booked'),
    (3,  'Washing Machine', 'Water leaking',             CURRENT_DATE + 1, '09:00-11:00', 'booked'),
    (4,  'Microwave',       'Not heating',               CURRENT_DATE + 1, '11:00-13:00', 'booked'),
    (5,  'RO Purifier',     'Filter change',             CURRENT_DATE + 1, '11:00-13:00', 'booked'),
    (6,  'Geyser',          'Not heating water',         CURRENT_DATE + 1, '11:00-13:00', 'booked'),
    (7,  'AC',              'Loud noise from outdoor unit', CURRENT_DATE + 1, '14:00-16:00', 'booked'),
    (8,  'Washing Machine', 'Drum not spinning',         CURRENT_DATE + 1, '14:00-16:00', 'booked'),
    (9,  'Fridge',          'Water leaking inside',      CURRENT_DATE + 1, '16:00-18:00', 'booked'),
    (10, 'Microwave',       'Sparking sound',            CURRENT_DATE + 1, '16:00-18:00', 'booked');

-- Technician assignment. Capacity is 3 techs x 4 slots = 12; 10 are booked, so 2 slots are free:
--   14:00-16:00 with Imran (tech 3)  and  16:00-18:00 with Sunil (tech 2).
-- The 09:00-11:00 and 11:00-13:00 slots are completely full (used by test case 5).
INSERT INTO final_schedule (visit_id, technician_id, slot_range, source, reason)
SELECT a.visit_id, a.tech_id,
       tsrange((CURRENT_DATE + 1) + s.start_time, (CURRENT_DATE + 1) + s.end_time),
       'original', 'Original booking from the booking platform'
FROM (VALUES
    (1, 1, '09:00-11:00'), (2, 2, '09:00-11:00'), (3, 3, '09:00-11:00'),
    (4, 1, '11:00-13:00'), (5, 2, '11:00-13:00'), (6, 3, '11:00-13:00'),
    (7, 1, '14:00-16:00'), (8, 2, '14:00-16:00'),
    (9, 1, '16:00-18:00'), (10, 3, '16:00-18:00')
) AS a(visit_id, tech_id, slot_code)
JOIN time_slots s ON s.code = a.slot_code;

INSERT INTO waiting_list (customer_id, appliance_type, issue_summary, preferred_slot, priority_rank) VALUES
    (11, 'AC',              'Gas refill needed',      '09:00-11:00', 1),
    (12, 'Fridge',          'Door not sealing',       NULL,          2),
    (13, 'Washing Machine', 'Makes loud noise',       '14:00-16:00', 3),
    (14, 'RO Purifier',     'Water tastes bad',       '11:00-13:00', 4);
