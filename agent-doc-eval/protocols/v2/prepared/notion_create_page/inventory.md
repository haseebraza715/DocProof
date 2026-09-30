# Information inventory

Both conditions contain each fact below verbatim, in the same order.
Task, instruction, system prompt, scorer and proposed model settings are shared.

| Fact | RAW | OPT | Content |
|---|---|---|---|
| endpoint | present | present | Create a database page using requests.post at https://api.notion.com/v1/pages. |
| version | present | present | This task uses the 2022-06-28 Notion database API, not the newer data-source parent API. |
| environment | present | present | Read NOTION_TOKEN, NOTION_DATABASE_ID and NOTION_VERSION from environment variables. Default NOTION_VERSION to 2022-06-28. |
| headers | present | present | Headers are Authorization with Bearer followed by the token, Notion-Version with the version, and Content-Type application/json. |
| body | present | present | Send a JSON object via the json argument. Its parent.database_id is the database ID and its properties maps property names to value objects. |
| schema | present | present | Database types are Name:title, Status:status, Tags:multi_select, Due:date, Effort:number, Spec:url, Notes:rich_text, Owner:people. |
| title | present | present | A title value object has title as an array of text objects. Each text object has text.content as a string. Concatenate contents for the title. |
| status | present | present | A status value object has status.name as a string. Use status rather than select for the Status property. |
| tags | present | present | A multi_select value object has multi_select as an array of objects, each with name as a string. |
| date | present | present | A date value object has date.start as an ISO 8601 date or timestamp string. |
| number | present | present | A number value object has number as a JSON number, not a string or boolean. |
| url | present | present | A url value object has url as a string. |
| notes | present | present | A rich_text value object has rich_text as an array of text objects with text.content strings. A newline in the intended text must remain a newline after Python string parsing, not literal backslash-n characters. |
| people | present | present | A people value object has people as an array of user objects with id strings. For this task each placeholder user object contains only id. |
| writes | present | present | plain_text is response metadata, not a replacement for text.content in a write. |
| output | present | present | Return Python code only. Use placeholders for IDs and never include real credentials. |
