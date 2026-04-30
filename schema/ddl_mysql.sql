-- ============================================================
-- NICE Insurance — MySQL 8.0 DDL
-- Converted from Oracle DDL (Part I)
-- CS-GY 6083B Spring 2026 | Team NTV
-- ============================================================

DROP DATABASE IF EXISTS nice_insurance;
CREATE DATABASE nice_insurance
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;
USE nice_insurance;

-- ============================================================
-- TABLE 1: NTV_CUSTOMER (SUPERTYPE)
-- ============================================================
CREATE TABLE NTV_CUSTOMER (
    CUSTOMER_ID    INT            NOT NULL AUTO_INCREMENT,
    CUSTOMER_FNAME VARCHAR(100)   NOT NULL,
    CUSTOMER_LNAME VARCHAR(50)    NOT NULL,
    STREET         VARCHAR(100)   NOT NULL,
    CITY           VARCHAR(100)   NOT NULL,
    STATE          VARCHAR(100)   NOT NULL,
    ZIP            VARCHAR(10)    NOT NULL,
    CUST_GENDER    CHAR(1)        NULL,
    CUST_MARITAL   CHAR(1)        NOT NULL,
    CUST_TYPE      CHAR(1)        NOT NULL,
    CONSTRAINT NTV_CUSTOMER_PK      PRIMARY KEY (CUSTOMER_ID),
    CONSTRAINT NTV_CUST_GENDER_CHK  CHECK (CUST_GENDER IN ('M','F') OR CUST_GENDER IS NULL),
    CONSTRAINT NTV_CUST_MARITAL_CHK CHECK (CUST_MARITAL IN ('M','S','W')),
    CONSTRAINT NTV_CUST_TYPE_CHK    CHECK (CUST_TYPE IN ('A','H','B'))
);

-- ============================================================
-- TABLE 2: NTV_HOME_POLICY (SUBTYPE)
-- ============================================================
CREATE TABLE NTV_HOME_POLICY (
    HOME_POLICY_ID INT             NOT NULL AUTO_INCREMENT,
    START_DATE     DATE            NOT NULL,
    END_DATE       DATE            NOT NULL,
    PREMIUM_AMOUNT DECIMAL(10,2)   NOT NULL,
    STATUS         CHAR(1)         NOT NULL,
    CUSTOMER_ID    INT             NOT NULL,
    CONSTRAINT NTV_HOME_POLICY_PK      PRIMARY KEY (HOME_POLICY_ID),
    CONSTRAINT NTV_HOMEPOL_STATUS_CHK  CHECK (STATUS IN ('C','E')),
    CONSTRAINT NTV_HOMEPOL_DATE_CHK    CHECK (END_DATE > START_DATE),
    CONSTRAINT NTV_HOME_POL_CUST_FK    FOREIGN KEY (CUSTOMER_ID)
        REFERENCES NTV_CUSTOMER(CUSTOMER_ID)
);

-- ============================================================
-- TABLE 3: NTV_AUTO_POLICY (SUBTYPE)
-- ============================================================
CREATE TABLE NTV_AUTO_POLICY (
    AUTO_POLICY_ID INT             NOT NULL AUTO_INCREMENT,
    START_DATE     DATE            NOT NULL,
    END_DATE       DATE            NOT NULL,
    AUTO_PREMIUM   DECIMAL(10,2)   NOT NULL,
    STATUS         CHAR(1)         NOT NULL,
    CUSTOMER_ID    INT             NOT NULL,
    CONSTRAINT NTV_AUTO_POLICY_PK      PRIMARY KEY (AUTO_POLICY_ID),
    CONSTRAINT NTV_AUTOPOL_STATUS_CHK  CHECK (STATUS IN ('C','E')),
    CONSTRAINT NTV_AUTOPOL_DATE_CHK    CHECK (END_DATE > START_DATE),
    CONSTRAINT NTV_AUTO_POL_CUST_FK    FOREIGN KEY (CUSTOMER_ID)
        REFERENCES NTV_CUSTOMER(CUSTOMER_ID)
);

-- ============================================================
-- TABLE 4: NTV_HOME
-- ============================================================
CREATE TABLE NTV_HOME (
    HOME_ID              INT            NOT NULL AUTO_INCREMENT,
    PURCHASE_DATE        DATE           NOT NULL,
    PURCHASE_VALUE       DECIMAL(20,2)  NOT NULL,
    HOME_AREA            DECIMAL(10,2)  NOT NULL,
    HOME_TYPE            CHAR(1)        NOT NULL,
    AUTO_FIRE_NOTIF      TINYINT(1)     NOT NULL,
    HOME_SECURITY_SYSTEM TINYINT(1)     NOT NULL,
    SWIMMING_POOL        CHAR(1)        NULL,
    BASEMENT             TINYINT(1)     NOT NULL,
    HOME_POLICY_ID       INT            NOT NULL,
    CONSTRAINT NTV_HOME_PK          PRIMARY KEY (HOME_ID),
    CONSTRAINT NTV_HOME_TYPE_CHK    CHECK (HOME_TYPE IN ('S','M','C','T')),
    CONSTRAINT NTV_HOME_FIRE_CHK    CHECK (AUTO_FIRE_NOTIF IN (0,1)),
    CONSTRAINT NTV_HOME_SECURITY_CHK CHECK (HOME_SECURITY_SYSTEM IN (0,1)),
    CONSTRAINT NTV_HOME_BASEMENT_CHK CHECK (BASEMENT IN (0,1)),
    CONSTRAINT NTV_HOME_POOL_CHK    CHECK (SWIMMING_POOL IN ('U','O','I','M') OR SWIMMING_POOL IS NULL),
    CONSTRAINT NTV_HOME_POL_FK      FOREIGN KEY (HOME_POLICY_ID)
        REFERENCES NTV_HOME_POLICY(HOME_POLICY_ID)
);

-- ============================================================
-- TABLE 5: NTV_HOME_INVOICE
-- ============================================================
CREATE TABLE NTV_HOME_INVOICE (
    INVOICE_ID     INT            NOT NULL AUTO_INCREMENT,
    INVOICE_DATE   DATE           NOT NULL,
    DUE_DATE       DATE           NOT NULL,
    PAYMENT_DUE    DECIMAL(10,2)  NOT NULL,
    HOME_POLICY_ID INT            NOT NULL,
    CONSTRAINT NTV_HOME_INVOICE_PK   PRIMARY KEY (INVOICE_ID),
    CONSTRAINT NTV_HOMEINV_DATE_CHK  CHECK (DUE_DATE > INVOICE_DATE),
    CONSTRAINT NTV_H_INV_POL_FK      FOREIGN KEY (HOME_POLICY_ID)
        REFERENCES NTV_HOME_POLICY(HOME_POLICY_ID)
);

-- ============================================================
-- TABLE 6: NTV_HOME_PAYMENT
-- ============================================================
CREATE TABLE NTV_HOME_PAYMENT (
    PAYMENT_ID     INT            NOT NULL AUTO_INCREMENT,
    PAYMENT_DATE   DATE           NOT NULL,
    PAYMENT_AMOUNT DECIMAL(10,2)  NOT NULL,
    PAYMENT_METHOD VARCHAR(10)    NOT NULL,
    INVOICE_ID     INT            NOT NULL,
    CONSTRAINT NTV_HOME_PAYMENT_PK      PRIMARY KEY (PAYMENT_ID),
    CONSTRAINT NTV_HOMEPAY_METHOD_CHK   CHECK (PAYMENT_METHOD IN ('PayPal','Credit','Debit','Check')),
    CONSTRAINT NTV_H_INV_PAY_FK         FOREIGN KEY (INVOICE_ID)
        REFERENCES NTV_HOME_INVOICE(INVOICE_ID)
);

-- ============================================================
-- TABLE 7: NTV_AUTO_INVOICE
-- ============================================================
CREATE TABLE NTV_AUTO_INVOICE (
    INVOICE_ID     INT            NOT NULL AUTO_INCREMENT,
    INVOICE_DATE   DATE           NOT NULL,
    DUE_DATE       DATE           NOT NULL,
    PAYMENT_DUE    DECIMAL(10,2)  NOT NULL,
    AUTO_POLICY_ID INT            NOT NULL,
    CONSTRAINT NTV_AUTO_INVOICE_PK   PRIMARY KEY (INVOICE_ID),
    CONSTRAINT NTV_AUTOINV_DATE_CHK  CHECK (DUE_DATE > INVOICE_DATE),
    CONSTRAINT NTV_AUTO_INV_POL_FK   FOREIGN KEY (AUTO_POLICY_ID)
        REFERENCES NTV_AUTO_POLICY(AUTO_POLICY_ID)
);

-- ============================================================
-- TABLE 8: NTV_AUTO_PAYMENT
-- ============================================================
CREATE TABLE NTV_AUTO_PAYMENT (
    PAYMENT_ID     INT            NOT NULL AUTO_INCREMENT,
    PAYMENT_DATE   DATE           NOT NULL,
    PAYMENT_AMOUNT DECIMAL(10,2)  NOT NULL,
    PAYMENT_METHOD VARCHAR(10)    NOT NULL,
    INVOICE_ID     INT            NOT NULL,
    CONSTRAINT NTV_AUTO_PAYMENT_PK      PRIMARY KEY (PAYMENT_ID),
    CONSTRAINT NTV_AUTOPAY_METHOD_CHK   CHECK (PAYMENT_METHOD IN ('PayPal','Credit','Debit','Check')),
    CONSTRAINT NTV_AUTO_PAY_INV_FK      FOREIGN KEY (INVOICE_ID)
        REFERENCES NTV_AUTO_INVOICE(INVOICE_ID)
);

-- ============================================================
-- TABLE 9: NTV_VEHICLE
-- ============================================================
CREATE TABLE NTV_VEHICLE (
    VEHICLE_ID     INT            NOT NULL AUTO_INCREMENT,
    VEHICLE_VIN    VARCHAR(17)    NOT NULL,
    VEHICLE_MAKE   VARCHAR(100)   NOT NULL,
    VEHICLE_MODEL  VARCHAR(30)    NOT NULL,
    VEHICLE_YEAR   SMALLINT       NOT NULL,
    VEHICLE_STATUS CHAR(1)        NOT NULL,
    AUTO_POLICY_ID INT            NOT NULL,
    CONSTRAINT NTV_VEHICLE_PK       PRIMARY KEY (VEHICLE_ID),
    CONSTRAINT NTV_VIN_UQ           UNIQUE (VEHICLE_VIN),
    CONSTRAINT NTV_VEH_STATUS_CHK   CHECK (VEHICLE_STATUS IN ('L','F','O')),
    CONSTRAINT NTV_V_POL_FK         FOREIGN KEY (AUTO_POLICY_ID)
        REFERENCES NTV_AUTO_POLICY(AUTO_POLICY_ID)
);

-- ============================================================
-- TABLE 10: NTV_DRIVER
-- ============================================================
CREATE TABLE NTV_DRIVER (
    DRIVER_ID    INT            NOT NULL AUTO_INCREMENT,
    LICENSE_NUM  VARCHAR(15)    NOT NULL,
    DRIVER_FNAME VARCHAR(100)   NOT NULL,
    DRIVER_LNAME VARCHAR(100)   NOT NULL,
    DRIVER_DOB   DATE           NOT NULL,
    VEHICLE_ID   INT            NOT NULL,
    CONSTRAINT NTV_DRIVER_PK   PRIMARY KEY (DRIVER_ID),
    CONSTRAINT NTV_LIC_UQ      UNIQUE (LICENSE_NUM),
    CONSTRAINT NTV_V_DRIV_FK   FOREIGN KEY (VEHICLE_ID)
        REFERENCES NTV_VEHICLE(VEHICLE_ID)
);

-- ============================================================
-- TABLE 11: NTV_USERS (NEW — Part II Authentication)
-- ============================================================
CREATE TABLE NTV_USERS (
    USER_ID       INT            NOT NULL AUTO_INCREMENT,
    EMAIL         VARCHAR(255)   NOT NULL,
    PASSWORD_HASH VARCHAR(255)   NOT NULL,
    ROLE          VARCHAR(10)    NOT NULL DEFAULT 'customer',
    CUSTOMER_ID   INT            NULL,
    CREATED_AT    TIMESTAMP      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT NTV_USERS_PK        PRIMARY KEY (USER_ID),
    CONSTRAINT NTV_USERS_EMAIL_UQ  UNIQUE (EMAIL),
    CONSTRAINT NTV_USERS_ROLE_CHK  CHECK (ROLE IN ('customer','employee')),
    CONSTRAINT NTV_USERS_CUST_FK   FOREIGN KEY (CUSTOMER_ID)
        REFERENCES NTV_CUSTOMER(CUSTOMER_ID)
);

-- ============================================================
-- MYSQL ARC TRIGGERS (replaces Oracle triggers)
-- Enforce supertype/subtype arc: HOME_POLICY → customer type H or B
--                                AUTO_POLICY → customer type A or B
-- ============================================================

DELIMITER $$

CREATE TRIGGER ARC_FK_NTV_HOME_POLICY_INS
BEFORE INSERT ON NTV_HOME_POLICY
FOR EACH ROW
BEGIN
    DECLARE v_type CHAR(1);
    SELECT CUST_TYPE INTO v_type
    FROM NTV_CUSTOMER
    WHERE CUSTOMER_ID = NEW.CUSTOMER_ID;
    IF v_type NOT IN ('H','B') THEN
        SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Arc violation: NTV_HOME_POLICY customer must have CUST_TYPE H or B';
    END IF;
END$$

CREATE TRIGGER ARC_FK_NTV_HOME_POLICY_UPD
BEFORE UPDATE ON NTV_HOME_POLICY
FOR EACH ROW
BEGIN
    DECLARE v_type CHAR(1);
    SELECT CUST_TYPE INTO v_type
    FROM NTV_CUSTOMER
    WHERE CUSTOMER_ID = NEW.CUSTOMER_ID;
    IF v_type NOT IN ('H','B') THEN
        SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Arc violation: NTV_HOME_POLICY customer must have CUST_TYPE H or B';
    END IF;
END$$

CREATE TRIGGER ARC_FK_NTV_AUTO_POLICY_INS
BEFORE INSERT ON NTV_AUTO_POLICY
FOR EACH ROW
BEGIN
    DECLARE v_type CHAR(1);
    SELECT CUST_TYPE INTO v_type
    FROM NTV_CUSTOMER
    WHERE CUSTOMER_ID = NEW.CUSTOMER_ID;
    IF v_type NOT IN ('A','B') THEN
        SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Arc violation: NTV_AUTO_POLICY customer must have CUST_TYPE A or B';
    END IF;
END$$

CREATE TRIGGER ARC_FK_NTV_AUTO_POLICY_UPD
BEFORE UPDATE ON NTV_AUTO_POLICY
FOR EACH ROW
BEGIN
    DECLARE v_type CHAR(1);
    SELECT CUST_TYPE INTO v_type
    FROM NTV_CUSTOMER
    WHERE CUSTOMER_ID = NEW.CUSTOMER_ID;
    IF v_type NOT IN ('A','B') THEN
        SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Arc violation: NTV_AUTO_POLICY customer must have CUST_TYPE A or B';
    END IF;
END$$

DELIMITER ;
