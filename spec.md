Build an OCR System(Document, handwritten text extraction for Indic Languages telugu,hindi,bengali,malyalam,english,kannada, gujarathi... and many more) in fastapi microservice which allows document as input and does ocr extraction to it and sendback the generated content, its for medical documents.
Think and work, the documents uploaded should be stored in local only so futher i can use them for finetuning any models with the examples

We use 1)Google cloud vision as primary for OCR,Openai for structure and refining Raw ocr text
2)Openai ocr as secondary for both ocr and structure of rawtext. and these should be managed in env which is primary and which is secondary.