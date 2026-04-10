import os
from langchain_community.document_loaders import DirectoryLoader, PyMuPDFLoader, TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.embeddings import OllamaEmbeddings
from langchain_community.vectorstores import Chroma

# 設定路徑 (因為程式會在 Docker 內執行，路徑基於 backend 資料夾)
DOCS_DIR = "./docs"
DB_DIR = "./chroma_db"

def main():
    if not os.path.exists(DOCS_DIR):
        print(f"找不到 {DOCS_DIR} 資料夾，請建立並放入文件。")
        return

    print("1. 開始讀取文件...")
    # 設定支援的檔案類型與對應的 Loader
    loaders = {
        ".txt": DirectoryLoader(DOCS_DIR, glob="**/*.txt", loader_cls=TextLoader),
        ".pdf": DirectoryLoader(DOCS_DIR, glob="**/*.pdf", loader_cls=PyMuPDFLoader)
    }
    
    documents = []
    for ext, loader in loaders.items():
        try:
            docs = loader.load()
            documents.extend(docs)
            print(f" - 成功載入 {len(docs)} 份 {ext} 文件")
        except Exception as e:
            print(f" - 讀取 {ext} 檔案時發生錯誤或無此類檔案: {e}")

    if not documents:
        print("錯誤：沒有讀取到任何內容，請確認文件不是空白的。")
        return

    print("2. 正在將文件切分為小區塊...")
    # chunk_size 代表每次切幾字，chunk_overlap 讓段落之間保留重疊，避免語意斷裂
    text_splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=50)
    chunks = text_splitter.split_documents(documents)
    print(f" - 共切分成 {len(chunks)} 個區塊")

    print("3. 初始化向量模型...")
    # 指定呼叫 Docker 內的 ollama 服務，並使用 nomic-embed-text 模型
    embeddings = OllamaEmbeddings(
        model="nomic-embed-text",
        base_url="http://ollama:11434"
    )

    print("4. 建立 Chroma 向量資料庫並儲存...")
    db = Chroma.from_documents(
        documents=chunks,
        embedding=embeddings,
        persist_directory=DB_DIR
    )
    print(f"完成！資料庫已儲存至 {DB_DIR} 資料夾。")

if __name__ == "__main__":
    main()