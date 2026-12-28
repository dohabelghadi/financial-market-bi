// Asset query (create DataFolder text parameter first)
let
    Source = Csv.Document(File.Contents(DataFolder & "\Asset.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Promoted, {{"AssetID", Int64.Type}, {"Symbol", type text}, {"AssetName", type text}, {"Currency", type text}}, "en-US")
in
    Typed

// FinancialData query (create DataFolder text parameter first)
let
    Source = Csv.Document(File.Contents(DataFolder & "\FinancialData.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Promoted, {{"Symbol", type text}, {"Date", type datetime}, {"Open", type number}, {"High", type number}, {"Low", type number}, {"Close", type number}, {"Volume", Int64.Type}, {"RSI_14", type number}, {"MACD", type number}, {"MACD_Signal", type number}, {"MACD_Histogram", type number}, {"Market_Trend", type text}, {"UpdatedAt", type datetime}}, "en-US")
in
    Typed
