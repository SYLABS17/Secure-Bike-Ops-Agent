IF DB_ID(N'$(MasterDb)') IS NULL CREATE DATABASE [$(MasterDb)];
IF DB_ID(N'$(PartsDb)') IS NULL CREATE DATABASE [$(PartsDb)];
IF DB_ID(N'$(ProductionDb)') IS NULL CREATE DATABASE [$(ProductionDb)];
IF DB_ID(N'$(LogisticsDb)') IS NULL CREATE DATABASE [$(LogisticsDb)];
IF DB_ID(N'$(SalesDb)') IS NULL CREATE DATABASE [$(SalesDb)];
GO