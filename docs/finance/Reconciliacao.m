// Power Query M — copy into Excel's Advanced Editor as a blank query.
// Prerequisite: in workbook, named cell PastaDados points to the folder with the
// three original Olist CSVs, already hash-verified by python -m pipeline download.
// This is an import recipe, not an embedded or Excel-runtime-tested connection.
let
    FolderValue = Excel.CurrentWorkbook(){[Name="PastaDados"]}[Content]{0}[Column1],
    Folder = if FolderValue = null or Text.Trim(Text.From(FolderValue)) = ""
             then error "Informe a pasta dos CSVs em Parâmetro!B4."
             else Text.Trim(Text.From(FolderValue)),
    Sep = if Text.Contains(Folder, "\") then "\" else "/",
    Prefix = if Text.EndsWith(Folder, "/") or Text.EndsWith(Folder, "\") then Folder else Folder & Sep,
    Read = (name as text, cols as list) as table =>
        Table.SelectColumns(
            Table.PromoteHeaders(
                Csv.Document(File.Contents(Prefix & name), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
                [PromoteAllScalars=true]),
            cols),
    Centavos = (x as nullable text) as number =>
        let n = if x = null or Text.Trim(x) = "" then error "Quantia ausente em uma linha presente."
                else Number.FromText(x, "en-US"),
            scaled = n * 100,
            rounded = Number.Round(scaled, 0, RoundingMode.AwayFromZero)
        in if n < 0 or Number.Abs(scaled - rounded) > 0.00001
           then error "Quantia fora do contrato de centavos."
           else Int64.From(rounded),
    Unique = (t as table, key as list) as logical =>
        Table.RowCount(t) = Table.RowCount(Table.Distinct(Table.SelectColumns(t,key)))
        and Table.RowCount(Table.SelectRows(t, each List.NonNullCount(Record.ToList(Record.SelectFields(_,key))) < List.Count(key))) = 0,
    Orders0 = Read("olist_orders_dataset.csv", {"order_id","order_status","order_purchase_timestamp"}),
    Orders = Table.Buffer(Table.TransformColumns(Orders0, {
        {"order_purchase_timestamp", each Text.Start(_,10), type text}})),
    Items0 = Read("olist_order_items_dataset.csv", {"order_id","order_item_id","price","freight_value"}),
    Items = Table.Buffer(Table.TransformColumns(
        Table.TransformColumnTypes(Items0,{{"order_item_id",Int64.Type}},"en-US"),
        {{"price",Centavos,Int64.Type},{"freight_value",Centavos,Int64.Type}})),
    Payments0 = Read("olist_order_payments_dataset.csv", {"order_id","payment_sequential","payment_value"}),
    Payments = Table.Buffer(Table.TransformColumns(
        Table.TransformColumnTypes(Payments0,{{"payment_sequential",Int64.Type}},"en-US"),
        {{"payment_value",Centavos,Int64.Type}})),
    ValidOrders = Table.RowCount(Table.SelectRows(Orders, each [order_id] = null or [order_id] = ""
        or [order_status] = null or [order_status] = "" or [order_purchase_timestamp] = null
        or [order_purchase_timestamp] = "")) = 0 and Unique(Orders,{"order_id"}),
    ValidItems = Unique(Items,{"order_id","order_item_id"})
        and Table.IsEmpty(Table.NestedJoin(Items,{"order_id"},Orders,{"order_id"},"parent",JoinKind.LeftAnti)),
    ValidPayments = Unique(Payments,{"order_id","payment_sequential"})
        and Table.IsEmpty(Table.NestedJoin(Payments,{"order_id"},Orders,{"order_id"},"parent",JoinKind.LeftAnti)),
    Checked = if ValidOrders and ValidItems and ValidPayments then Orders
              else error "Chave ausente, duplicada ou órfã nos CSVs.",
    ItemAgg = Table.Group(Items, {"order_id"}, {
        {"item_lines", each Table.RowCount(_), Int64.Type},
        {"item_cents", each List.Sum([price]), Int64.Type},
        {"freight_cents", each List.Sum([freight_value]), Int64.Type}}),
    PaymentAgg = Table.Group(Payments, {"order_id"}, {
        {"payment_lines", each Table.RowCount(_), Int64.Type},
        {"payment_cents", each List.Sum([payment_value]), Int64.Type}}),
    JoinI = Table.ExpandTableColumn(Table.NestedJoin(Checked,{"order_id"},ItemAgg,{"order_id"},"Items",JoinKind.LeftOuter),
        "Items",{"item_lines","item_cents","freight_cents"}),
    JoinP = Table.ExpandTableColumn(Table.NestedJoin(JoinI,{"order_id"},PaymentAgg,{"order_id"},"Payments",JoinKind.LeftOuter),
        "Payments",{"payment_lines","payment_cents"}),
    Counts = Table.ReplaceValue(JoinP,null,0,Replacer.ReplaceValue,{"item_lines","payment_lines"}),
    ZeroBookOnly = (x as nullable number) as number => if x = null then 0 else x,
    Book = Table.AddColumn(Counts,"book_delta_cents",each ZeroBookOnly([payment_cents]) -
        ZeroBookOnly([item_cents]) - ZeroBookOnly([freight_cents]),Int64.Type),
    Comparable = Table.AddColumn(Book,"comparable_delta_cents",
        each if [item_lines] > 0 and [payment_lines] > 0 then [book_delta_cents] else null, Int64.Type),
    Classification = Table.AddColumn(Comparable,"review_class",each
        if [item_lines] = 0 and [payment_lines] = 0 then "no_both"
        else if [item_lines] = 0 then "no_items"
        else if [payment_lines] = 0 then "no_payments"
        else if [book_delta_cents] > 0 then "positive"
        else if [book_delta_cents] < 0 then "negative"
        else "match",type text),
    Renamed = Table.RenameColumns(Classification,{{"order_purchase_timestamp","purchase_date"}}),
    Result = Table.ReorderColumns(Renamed,{"order_id","purchase_date","order_status","item_lines","payment_lines",
        "item_cents","freight_cents","payment_cents","book_delta_cents","comparable_delta_cents","review_class"})
in
    Table.Sort(Result,{{"order_id",Order.Ascending}})
