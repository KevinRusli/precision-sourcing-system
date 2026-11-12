-- =====================================================================
-- Precision Engineering Sourcing System - schema (MySQL 8.0+)
--
-- 10 tables, all in 3NF. Run inside your database, for example:
--   CREATE DATABASE precision_sourcing CHARACTER SET utf8mb4;
--   USE precision_sourcing;
-- (python setup_db.py does this for you.)
-- =====================================================================

-- ---------------------------------------------------------------------
-- 1. Employee: fixed staff list plus external auditors.
--    Role decides what a person can do, so there is no separate
--    Internal/External column (that would be a transitive dependency).
-- ---------------------------------------------------------------------
CREATE TABLE Employee (
    EmployeeID   INT          NOT NULL AUTO_INCREMENT,
    FullName     VARCHAR(100) NOT NULL,
    Role         VARCHAR(30)  NOT NULL,
    PasswordHash VARCHAR(255) NOT NULL,
    PRIMARY KEY (EmployeeID),
    UNIQUE KEY uq_employee_fullname (FullName),
    CONSTRAINT chk_employee_role CHECK (
        Role IN ('Engineer', 'Scrum Master', 'Project Manager', 'External Auditor')
    )
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- 2. Project
-- ---------------------------------------------------------------------
CREATE TABLE Project (
    ProjectID   INT          NOT NULL AUTO_INCREMENT,
    ProjectName VARCHAR(150) NOT NULL,
    StartDate   DATE         NOT NULL,
    PRIMARY KEY (ProjectID)
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- 3. Supplier
-- ---------------------------------------------------------------------
CREATE TABLE Supplier (
    SupplierID  INT          NOT NULL AUTO_INCREMENT,
    CompanyName VARCHAR(150) NOT NULL,
    ContactInfo VARCHAR(255) NOT NULL,
    PRIMARY KEY (SupplierID)
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- 4. SupplyResources: the component or material a project needs.
--    ChemicalComposition never changes (enforced by a trigger).
-- ---------------------------------------------------------------------
CREATE TABLE SupplyResources (
    ResourceID          INT          NOT NULL AUTO_INCREMENT,
    ProjectID           INT          NOT NULL,
    ResourceName        VARCHAR(150) NOT NULL,
    ChemicalComposition TEXT         NOT NULL,
    PRIMARY KEY (ResourceID),
    CONSTRAINT fk_resource_project
        FOREIGN KEY (ProjectID) REFERENCES Project (ProjectID)
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- 5. SupplyOrder: links a resource to the supplier that provided it.
--    One resource can be ordered from many suppliers and one supplier
--    can provide many resources (many-to-many through this table).
-- ---------------------------------------------------------------------
CREATE TABLE SupplyOrder (
    OrderID    INT            NOT NULL AUTO_INCREMENT,
    ResourceID INT            NOT NULL,
    SupplierID INT            NOT NULL,
    Quantity   DECIMAL(10, 2) NOT NULL,
    OrderDate  DATE           NOT NULL,
    PRIMARY KEY (OrderID),
    CONSTRAINT fk_order_resource
        FOREIGN KEY (ResourceID) REFERENCES SupplyResources (ResourceID),
    CONSTRAINT fk_order_supplier
        FOREIGN KEY (SupplierID) REFERENCES Supplier (SupplierID),
    CONSTRAINT chk_order_quantity CHECK (Quantity > 0)
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- 6. Equipment: a physical object delivered by an order.
--    No ProjectID here: Equipment -> SupplyOrder -> SupplyResources
--    -> Project already gives the project (keeps the table in 3NF).
-- ---------------------------------------------------------------------
CREATE TABLE Equipment (
    EquipmentID   INT          NOT NULL AUTO_INCREMENT,
    OrderID       INT          NOT NULL,
    EquipmentType VARCHAR(100) NOT NULL,
    EquipmentName VARCHAR(150) NOT NULL,
    DamagesStatus VARCHAR(30)  NOT NULL DEFAULT 'No Damage',
    PictureURL    VARCHAR(500) NULL,
    PRIMARY KEY (EquipmentID),
    CONSTRAINT fk_equipment_order
        FOREIGN KEY (OrderID) REFERENCES SupplyOrder (OrderID),
    CONSTRAINT chk_equipment_damage CHECK (
        DamagesStatus IN ('No Damage', 'Minor', 'Major', 'Faulty')
    )
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- 7. InitialReport: the one-time inspection done when the object
--    arrives (stress test, laser scan, dimensions, QC notes).
--    EquipmentID is UNIQUE, so the relationship is one-to-one.
-- ---------------------------------------------------------------------
CREATE TABLE InitialReport (
    InitialReportID INT          NOT NULL AUTO_INCREMENT,
    EquipmentID     INT          NOT NULL,
    InspectorID     INT          NOT NULL,
    InspectionDate  DATE         NOT NULL,
    LaserScanURL    VARCHAR(500) NULL,
    DimensionData   VARCHAR(255) NULL,
    TestData        TEXT         NULL,
    QCNotes         TEXT         NULL,
    FindingsSummary TEXT         NOT NULL,
    ApprovalStatus  VARCHAR(30)  NOT NULL DEFAULT 'Pending',
    PRIMARY KEY (InitialReportID),
    UNIQUE KEY uq_report_equipment (EquipmentID),
    CONSTRAINT fk_report_equipment
        FOREIGN KEY (EquipmentID) REFERENCES Equipment (EquipmentID),
    CONSTRAINT fk_report_inspector
        FOREIGN KEY (InspectorID) REFERENCES Employee (EmployeeID),
    CONSTRAINT chk_report_approval CHECK (
        ApprovalStatus IN ('Pending', 'Approved', 'Rejected')
    )
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- 8. MaintenanceRecord: one maintenance job on one piece of equipment.
--    It records the whole story, not only the problem:
--      PartServiced    = which part of the machine was changed or fixed
--      ProblemFound    = the specific problem
--      WorkDescription = what was done to solve it
--      HealthAfter     = condition of the equipment when the job ended
--    The CURRENT health of a machine is the HealthAfter of its latest
--    record. It is not stored again in Equipment (that would be a copy
--    of the same fact and break 3NF).
-- ---------------------------------------------------------------------
CREATE TABLE MaintenanceRecord (
    MaintenanceID   INT          NOT NULL AUTO_INCREMENT,
    EquipmentID     INT          NOT NULL,
    EmployeeID      INT          NOT NULL,
    MaintenanceDate DATETIME     NOT NULL,
    MaintenanceType VARCHAR(30)  NOT NULL,
    PartServiced    VARCHAR(150) NULL,
    ProblemFound    TEXT         NOT NULL,
    WorkDescription TEXT         NOT NULL,
    HealthAfter     VARCHAR(30)  NOT NULL,
    PRIMARY KEY (MaintenanceID),
    CONSTRAINT fk_maintenance_equipment
        FOREIGN KEY (EquipmentID) REFERENCES Equipment (EquipmentID),
    CONSTRAINT fk_maintenance_employee
        FOREIGN KEY (EmployeeID) REFERENCES Employee (EmployeeID),
    CONSTRAINT chk_maintenance_type CHECK (
        MaintenanceType IN ('Inspection', 'Repair', 'Replacement', 'Calibration')
    ),
    CONSTRAINT chk_maintenance_health CHECK (
        HealthAfter IN ('Good', 'Fair', 'Poor', 'Out of Service')
    )
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- 9. TechnicalRecord: versioned specification of a resource.
--    RECURSIVE RELATIONSHIP: ParentRecordID points back to RecordID in
--    this same table. NULL = first version; every amendment is a new
--    row whose parent is the version it replaces, so nothing is lost.
-- ---------------------------------------------------------------------
CREATE TABLE TechnicalRecord (
    RecordID          INT       NOT NULL AUTO_INCREMENT,
    ResourceID        INT       NOT NULL,
    ParentRecordID    INT       NULL,
    VersionNumber     INT       NOT NULL,
    SpecificationData TEXT      NOT NULL,
    ChangeReason      TEXT      NULL,
    CreatedAt         TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CreatedByID       INT       NOT NULL,
    PRIMARY KEY (RecordID),
    UNIQUE KEY uq_record_version (ResourceID, VersionNumber),
    UNIQUE KEY uq_record_parent (ParentRecordID),
    CONSTRAINT fk_record_resource
        FOREIGN KEY (ResourceID) REFERENCES SupplyResources (ResourceID),
    CONSTRAINT fk_record_parent
        FOREIGN KEY (ParentRecordID) REFERENCES TechnicalRecord (RecordID),
    CONSTRAINT fk_record_creator
        FOREIGN KEY (CreatedByID) REFERENCES Employee (EmployeeID),
    CONSTRAINT chk_record_version CHECK (VersionNumber >= 1)
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- 10. ExternalAuditExport: log of every technical history file sent to
--     an external auditor. Two foreign keys point to Employee:
--       ExportedByID = internal employee who sent the file
--       AuditorID    = external auditor who received it
--     FileHash is the SHA-256 of the exported file, used to detect
--     tampering. ClearDate stays NULL until the file is returned/cleared.
-- ---------------------------------------------------------------------
CREATE TABLE ExternalAuditExport (
    ExportID        INT         NOT NULL AUTO_INCREMENT,
    RecordID        INT         NOT NULL,
    AuditorID       INT         NOT NULL,
    ExportedByID    INT         NOT NULL,
    ExportDate      DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ClearDate       DATE        NULL,
    ClearanceStatus VARCHAR(30) NOT NULL DEFAULT 'Shared',
    FileHash        CHAR(64)    NOT NULL,
    PRIMARY KEY (ExportID),
    CONSTRAINT fk_export_record
        FOREIGN KEY (RecordID) REFERENCES TechnicalRecord (RecordID),
    CONSTRAINT fk_export_auditor
        FOREIGN KEY (AuditorID) REFERENCES Employee (EmployeeID),
    CONSTRAINT fk_export_exporter
        FOREIGN KEY (ExportedByID) REFERENCES Employee (EmployeeID),
    CONSTRAINT chk_export_status CHECK (
        ClearanceStatus IN ('Shared', 'Returned', 'Cleared', 'Leaked')
    ),
    CONSTRAINT chk_export_cleardate CHECK (
        ClearanceStatus NOT IN ('Returned', 'Cleared') OR ClearDate IS NOT NULL
    )
) ENGINE = InnoDB;
