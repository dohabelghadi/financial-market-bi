IF DB_ID('FinancialBI') IS NULL
BEGIN
    CREATE DATABASE FinancialBI;
END;
GO

USE FinancialBI;
GO


IF OBJECT_ID('dbo.Asset', 'U') IS NULL
CREATE TABLE dbo.Asset
(
    AssetID INT IDENTITY(1,1) PRIMARY KEY,

    Symbol VARCHAR(20) NOT NULL UNIQUE,

    AssetName NVARCHAR(100) NOT NULL,

    Currency VARCHAR(10) NOT NULL
);
GO


IF OBJECT_ID('dbo.FinancialData', 'U') IS NULL
CREATE TABLE dbo.FinancialData
(
    Symbol VARCHAR(20) NOT NULL,

    [Date] DATETIME2(0) NOT NULL,

    [Open] DECIMAL(18,6) NOT NULL,

    High DECIMAL(18,6) NOT NULL,

    Low DECIMAL(18,6) NOT NULL,

    [Close] DECIMAL(18,6) NOT NULL,

    Volume BIGINT NOT NULL,

    RSI_14 DECIMAL(10,6) NULL,

    MACD DECIMAL(18,8) NULL,

    MACD_Signal DECIMAL(18,8) NULL,

    MACD_Histogram DECIMAL(18,8) NULL,

    Market_Trend VARCHAR(10) NULL,

    UpdatedAt DATETIME2(0) NOT NULL
        DEFAULT SYSUTCDATETIME(),

    CONSTRAINT PK_FinancialData
        PRIMARY KEY (Symbol, [Date]),

    CONSTRAINT FK_FinancialData_Asset
        FOREIGN KEY (Symbol)
        REFERENCES dbo.Asset(Symbol),

    CONSTRAINT CK_Market_Trend
        CHECK (
            Market_Trend IN (
                'Bullish',
                'Bearish',
                'Neutral'
            )
        ),

    CONSTRAINT CK_RSI
        CHECK (RSI_14 BETWEEN 0 AND 100),

    CONSTRAINT CK_OHLC CHECK ([Open] > 0 AND [Close] > 0 AND Low > 0 AND High >= [Open] AND High >= [Close] AND Low <= [Open] AND Low <= [Close]),
    CONSTRAINT CK_Volume
        CHECK (Volume >= 0)
);
GO

IF NOT EXISTS (SELECT 1 FROM dbo.Asset WHERE Symbol = 'AAPL')
INSERT INTO dbo.Asset
(
    Symbol,
    AssetName,
    Currency
)
VALUES
(
    'AAPL',
    'Apple Inc.',
    'USD'
);
GO
