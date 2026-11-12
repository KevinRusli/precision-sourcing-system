-- =====================================================================
-- Precision Engineering Sourcing System - sample data
--
-- Run after 01_schema.sql and 02_triggers.sql.
-- All demo accounts share one demo password (see README.md). Only the
-- salted hash is stored here, never the password itself.
-- =====================================================================

-- Fixed employee list: three engineers, one scrum master, one project
-- manager, plus two external auditors.
INSERT INTO Employee (EmployeeID, FullName, Role, PasswordHash) VALUES
    (1, 'Kevin',       'Engineer',         'pbkdf2_sha256$200000$f4ff2ccaefd0a4ecc4ad9bf4ab3a5ff7$c24d0750d28d8b27ca273f3de4de74bd2295f9b1d8bca6d71fa7e04366654d3d'),
    (2, 'Hassan',      'Engineer',         'pbkdf2_sha256$200000$e51d4ae053489052a8008c052ed3e578$ca39bc1018265c9eea613919427b5e6d74f7f32ecfbd5a575bad71d9158ed5de'),
    (3, 'Hui Ming',    'Engineer',         'pbkdf2_sha256$200000$c568e5d22de0e27c3a36de2656690c26$85d08bf59db4325ac5bb4ef34107f2a4e1b0658b8a3a80e70bed10ea4e6b3fde'),
    (4, 'Syed',        'Scrum Master',     'pbkdf2_sha256$200000$cf9c42ae8603fe95daa02cc792f58fdd$fb9ddb4152f0d3449e42b396b3decf2ffc0ce6c2926b7f96f0a218aff0459ed8'),
    (5, 'Darryl',      'Project Manager',  'pbkdf2_sha256$200000$8c010d5b9a728fb397a1713d1bc32eff$501da2ea4f4c494d41d2317b61147c3b8efd748e29951d3df486ed19fba659d4'),
    (6, 'Nadia Lim',   'External Auditor', 'pbkdf2_sha256$200000$ac59a16720f5f1871817fde86484f954$4af1e14b8595d4fe5162c911b01c6b37970b59a1a95076c955714017d3d5449c'),
    (7, 'Farid Osman', 'External Auditor', 'pbkdf2_sha256$200000$fbb084ae5ab93d0f4a37deced866f8ed$1dbdfdf16f41b01e303e74502c274cdd5406c933202e76f307a4fb00f6f523a3');

INSERT INTO Project (ProjectID, ProjectName, StartDate) VALUES
    (1, 'Turbine Blade Assembly',  '2026-01-12'),
    (2, 'Hydraulic Actuator Line', '2026-03-02');

INSERT INTO Supplier (SupplierID, CompanyName, ContactInfo) VALUES
    (1, 'Borneo Alloy Works',        'sales@borneoalloy.example | +60 82-555 0101'),
    (2, 'Kinabalu Precision Metals', 'orders@kinabalupm.example | +60 88-555 0144'),
    (3, 'Straits Polymer Supply',    'contact@straitspolymer.example | +60 4-555 0190');

INSERT INTO SupplyResources (ResourceID, ProjectID, ResourceName, ChemicalComposition) VALUES
    (1, 1, 'Titanium Blade Blank',     'Ti 89.5%, Al 6.1%, V 4.0%, Fe 0.25%, O 0.15%'),
    (2, 1, 'Inconel Retaining Bolt M8', 'Ni 52.5%, Cr 19.0%, Fe 18.5%, Nb 5.1%, Mo 3.0%, Ti 0.9%, Al 0.5%'),
    (3, 2, 'Actuator Piston Rod',      'Fe 96.8%, Cr 1.0%, Mn 0.85%, C 0.40%, Si 0.25%, Mo 0.20%'),
    (4, 2, 'FKM Seal Ring',            'Fluoroelastomer (FKM) 72%, carbon black 22%, MgO 3%, Ca(OH)2 3%');

-- Resource 1 is ordered from two suppliers (redundancy) and supplier 2
-- provides two different resources: many-to-many through SupplyOrder.
INSERT INTO SupplyOrder (OrderID, ResourceID, SupplierID, Quantity, OrderDate) VALUES
    (1, 1, 1,  40.00, '2026-01-20'),
    (2, 1, 2,  25.00, '2026-02-03'),
    (3, 2, 2, 500.00, '2026-01-22'),
    (4, 3, 1,  60.00, '2026-03-10'),
    (5, 4, 3, 300.00, '2026-03-12');

INSERT INTO Equipment (EquipmentID, OrderID, EquipmentType, EquipmentName, DamagesStatus, PictureURL) VALUES
    (1, 1, 'Turbine Component',   'Blade Blank TB-0001',      'No Damage', 'https://files.example.com/equipment/tb-0001.jpg'),
    (2, 1, 'Turbine Component',   'Blade Blank TB-0002',      'Minor',     'https://files.example.com/equipment/tb-0002.jpg'),
    (3, 2, 'Turbine Component',   'Blade Blank TB-0101',      'Faulty',    'https://files.example.com/equipment/tb-0101.jpg'),
    (4, 3, 'Fastener',            'Retaining Bolt Lot RB-17', 'No Damage', NULL),
    (5, 4, 'Hydraulic Component', 'Piston Rod PR-0007',       'No Damage', NULL),
    (6, 5, 'Seal',                'Seal Ring Lot SR-03',      'No Damage', NULL);

-- One initial inspection per object. Equipment 6 has none yet so you
-- can add one in the GUI.
INSERT INTO InitialReport
    (InitialReportID, EquipmentID, InspectorID, InspectionDate, LaserScanURL, DimensionData,
     TestData, QCNotes, FindingsSummary, ApprovalStatus) VALUES
    (1, 1, 1, '2026-01-28', 'https://files.example.com/scans/tb-0001.ply', '412.00 mm blade length',
     'Stress test: 620 MPa for 1,000,000 cycles, no crack initiation.',
     'Surface finish within limits.',
     'Meets drawing and material certificate.', 'Approved'),
    (2, 2, 2, '2026-01-28', 'https://files.example.com/scans/tb-0002.ply', '412.04 mm blade length',
     'Stress test: 620 MPa for 1,000,000 cycles, no crack initiation.',
     'Light handling scratch on the root, cosmetic only.',
     'Accepted with a minor cosmetic defect noted.', 'Approved'),
    (3, 3, 3, '2026-02-10', 'https://files.example.com/scans/tb-0101.ply', '411.81 mm blade length',
     'Stress test: crack initiation at 410,000 cycles.',
     'Root dimension out of tolerance, vibration marks on the trailing edge.',
     'Failed fatigue test. Referred to an external compliance auditor.', 'Rejected'),
    (4, 4, 1, '2026-01-30', NULL, '8.00 mm thread diameter',
     'Tensile test on 5 samples: mean 1,275 MPa.',
     NULL,
     'Lot meets tensile requirement.', 'Approved'),
    (5, 5, 2, '2026-03-18', 'https://files.example.com/scans/pr-0007.ply', '28.00 mm rod diameter',
     NULL,
     'Chrome plating thickness still to be confirmed.',
     'Dimensions correct, waiting for the plating check.', 'Pending');

-- Each job says what was wrong, which part was worked on, what was done
-- and how healthy the equipment was afterwards. Equipment 5 has two jobs,
-- so its current health is the result of the later one (Fair, then Good).
-- Equipment 4 and 6 have no maintenance yet.
INSERT INTO MaintenanceRecord
    (MaintenanceID, EquipmentID, EmployeeID, MaintenanceDate, MaintenanceType, PartServiced,
     ProblemFound, WorkDescription, HealthAfter) VALUES
    (1, 3, 3, '2026-02-11 10:00:00', 'Inspection', 'Trailing edge',
     'Fatigue crack 3 mm long at the trailing edge after the failed stress test.',
     'Tagged the blank as unusable and moved it to quarantine for the external audit.',
     'Out of Service'),
    (2, 1, 3, '2026-04-06 09:30:00', 'Inspection', 'Blade root',
     'Protective coating worn thin at the blade root.',
     'Cleaned the blade root and re-applied the protective coating.',
     'Good'),
    (3, 2, 1, '2026-04-06 11:00:00', 'Repair', 'Blade root surface',
     'Handling scratch 0.1 mm deep on the root, edges raised.',
     'Polished the scratch flat and re-measured the root. Still within tolerance, but monitor at the next service.',
     'Fair'),
    (4, 5, 2, '2026-05-14 14:15:00', 'Replacement', 'Rod wiper seal',
     'Oil film on the rod after 200 cycles. The wiper seal had hardened.',
     'Replaced the rod wiper seal and checked the rod for scoring. Light scoring found, re-check needed.',
     'Fair'),
    (5, 5, 2, '2026-06-20 09:00:00', 'Calibration', 'Rod straightness',
     'Follow-up after the seal replacement. No new leak, straightness not yet confirmed.',
     'Measured straightness at 0.03 mm per 300 mm and re-torqued the gland. Scoring polished out.',
     'Good');

-- Version chains (recursive relationship). ParentRecordID points to the
-- previous version of the same resource, NULL for the first version.
-- Resource 4 has no technical record yet so you can create one in the GUI.
INSERT INTO TechnicalRecord
    (RecordID, ResourceID, ParentRecordID, VersionNumber, SpecificationData, ChangeReason, CreatedAt, CreatedByID) VALUES
    (1, 1, NULL, 1,
     'Root tolerance +/-0.05 mm. Surface roughness Ra 0.8 um. Fatigue limit 620 MPa at 1,000,000 cycles.',
     NULL, '2026-01-15 10:00:00', 1);

INSERT INTO TechnicalRecord
    (RecordID, ResourceID, ParentRecordID, VersionNumber, SpecificationData, ChangeReason, CreatedAt, CreatedByID) VALUES
    (2, 1, 1, 2,
     'Root tolerance +/-0.03 mm. Surface roughness Ra 0.8 um. Fatigue limit 620 MPa at 1,000,000 cycles.',
     'Tightened root tolerance after the fatigue failure of TB-0101.', '2026-02-12 15:20:00', 2);

INSERT INTO TechnicalRecord
    (RecordID, ResourceID, ParentRecordID, VersionNumber, SpecificationData, ChangeReason, CreatedAt, CreatedByID) VALUES
    (3, 1, 2, 3,
     'Root tolerance +/-0.02 mm. Surface roughness Ra 0.4 um. Fatigue limit 650 MPa at 1,000,000 cycles.',
     'Client asked for a finer surface finish and a higher fatigue limit.', '2026-03-05 09:45:00', 1);

INSERT INTO TechnicalRecord
    (RecordID, ResourceID, ParentRecordID, VersionNumber, SpecificationData, ChangeReason, CreatedAt, CreatedByID) VALUES
    (4, 2, NULL, 1,
     'Thread M8 x 1.25, class 6g. Minimum tensile strength 1,240 MPa. Torque 32 Nm.',
     NULL, '2026-01-16 13:00:00', 3);

INSERT INTO TechnicalRecord
    (RecordID, ResourceID, ParentRecordID, VersionNumber, SpecificationData, ChangeReason, CreatedAt, CreatedByID) VALUES
    (5, 2, 4, 2,
     'Thread M8 x 1.25, class 6g. Minimum tensile strength 1,240 MPa. Torque 35 Nm.',
     'Torque raised after joint relaxation was measured in assembly.', '2026-02-20 16:10:00', 3);

INSERT INTO TechnicalRecord
    (RecordID, ResourceID, ParentRecordID, VersionNumber, SpecificationData, ChangeReason, CreatedAt, CreatedByID) VALUES
    (6, 3, NULL, 1,
     'Rod diameter 28.00 mm, tolerance f7. Hard chrome plating 20 to 30 um. Straightness 0.05 mm per 300 mm.',
     NULL, '2026-03-04 11:30:00', 2);
