# 第7回 解答

## 演習

<!-- アカウント ID・メールアドレス・トークン・パスワード・画面の URL は書かないでください。`aws sts get-caller-identity` の `Arn` にはメールアドレスが含まれるので貼りません。plan は、problem.md の STEP 3 の手順 5 のコマンド（`terraform show -no-color day7.tfplan | sed ...`）の結果から貼ります。終わらなかった STEP は、空欄のままでかまいません。 -->

- STEP 3 の plan の最後の行：
```text
Plan: 36 to add, 0 to change, 0 to destroy.
- STEP 3 の plan のうち、`aws_lambda_function.chat` のブロック（`# aws_lambda_function.chat will be created` の行から、対応する `}` まで）：

```text
  # aws_lambda_function.chat will be created
  + resource "aws_lambda_function" "chat" {
      + architectures                  = (known after apply)
      + arn                            = (known after apply)
      + code_sha256                    = (known after apply)
      + filename                       = "./.build/chat_lambda.zip"
      + function_name                  = "simplechat-chat"
      + handler                        = "index.lambda_handler"
      + id                             = (known after apply)
      + invoke_arn                     = (known after apply)
      + last_modified                  = (known after apply)
      + memory_size                    = 128
      + package_type                   = "Zip"
      + publish                        = false
      + qualified_arn                  = (known after apply)
      + qualified_invoke_arn           = (known after apply)
      + region                         = "us-east-1"
      + reserved_concurrent_executions = -1
      + response_streaming_invoke_arn  = (known after apply)
      + role                           = (known after apply)
      + runtime                        = "python3.14"
      + signing_job_arn                = (known after apply)
      + signing_profile_version_arn    = (known after apply)
      + skip_destroy                   = false
      + source_code_hash               = "97za2F2JQ5p2DkQFhVZZKgsRebHPG5rElraaqnXIPoM="
      + source_code_size               = (known after apply)
      + tags_all                       = {
          + "Environment" = "Dev"
          + "ManagedBy"   = "Terraform"
          + "Project"     = "simplechat"
        }
      + timeout                        = 30
      + version                        = (known after apply)

      + environment {
          + variables = {
              + "MODEL_ID"                = "us.amazon.nova-lite-v1:0"
              + "SHARED_BEDROCK_ROLE_ARN" = "arn:aws:iam::<ACCOUNT_ID>:role/simplechat-shared-bedrock"
            }
        }

      + ephemeral_storage (known after apply)

      + logging_config (known after apply)

      + tracing_config (known after apply)
    }
```

- STEP 4 の apply の最後の行：Apply complete! Resources: 36 added, 0 changed, 0 destroyed.
- STEP 4 の `cloudfront_distribution_id`：E29C1PVQZSVNVR
- STEP 5 のログイン前の API の結果（`curl` の 1 行目）：HTTP/2 401
- STEP 5 の Lambda のログ（STEP 5 の手順 7 のコマンドで表示された行）：

```text
Using model: us.amazon.nova-lite-v1:0
Bedrock response: usage={inputTokens: 8, outputTokens: 22, totalTokens: 30}
REPORT Duration: 2480.49 ms, Billed Duration: 2825 ms, Memory Size: 128 MB, Max Memory Used: 90 MB
```

- 気づき・疑問：

## 宿題

<!-- 基礎・実装・発展1・発展2の順に進め、できたところまで書いて提出します。 -->

- どこまで進んだか：実装まで完了。発展1は Codespaces での Gemini 接続と AWS の変更計画まで（Lambda 適用は未実施）。
- やったこと：AWS SSOでログインし、TerraformでSimpleChatを初回デプロイした。公開URLからCognito認証後にチャットを実行し、Nova Liteから回答が返ること、未認証APIが401になること、CloudWatch LogsにLambdaとBedrockの実行ログが残ることを確認した。
- 基礎の記録（動作・公開範囲・構成・月額試算）：
  CloudFront経由で公開し、Cognitoで許可した利用者のみログインできる構成を確認した。API Gateway→Lambda→Amazon Bedrock（Nova Lite）の経路で回答生成まで正常に動作した。未認証APIはHTTP 401となった。今回の実測は入力8 tokens、出力22 tokens。Nova Liteの単価を入力$0.06／100万tokens、出力$0.24／100万tokensとして月2万回利用すると、LLM推論料は約$0.12／月と試算した。
- AIツールを使った箇所と、自分で確かめた範囲：
  コマンドの確認や手順整理、answer.mdへの記録内容の整理にAIを利用した。AWS SSOでの認証、Terraform plan・applyの結果、公開URLでのログイン、チャット応答、未認証APIの401、CloudWatch Logsの内容は自分で画面と実行結果を確認した。
- 気づき・疑問：
  Terraformで構成をコード化しておくことで、CloudFront・Cognito・API Gateway・Lambda・Bedrockまでを一度に再現できることが分かった。一方で、実運用ではLLM利用料だけでなく、Lambda・CloudWatch・通信などを含めた全体の費用確認が必要だと感じた。

- AI ツールを使った箇所と、自分で確かめた範囲：発展1では AI が実装、接続確認、モックテストと Terraform plan を担当。

### 実装 の記録

<!-- 実装まで進んだら書きます。 -->

- 変更したところと理由：Lambda の Bedrock 呼び出し設定で maxTokens を 512 から 64 に変更した。短い質問では必要以上に長い回答を生成しないよう上限を下げ、生成量を抑えながら正常に回答できるか確認するため。
- plan の差分（最後の行と、変わるリソース）：
  Plan: 0 to add, 1 to change, 0 to destroy.
    変更対象は aws_lambda_function.chat の1リソースのみ。
- 変更の前後の結果（同じ質問での違い）：
  「こんにちは。1+1は？」で比較した。変更前は input 8 / output 22 / total 30 tokens、変更後は input 8 / output 20 / total 28 tokens だった。回答内容はいずれも「1+1は2」と正しく、短い質問では品質を維持したまま出力がわずかに短くなった。
- 戻したら、戻した結果：
  maxTokens を 64 から 512 に戻して再デプロイした。切り戻し後に terraform plan -detailed-exitcode を実行し、終了コード 0 となったため、AWS上の構成とローカル定義に差分がないことを確認した。

### 発展1 の記録

<!-- 発展1 まで進んだら書きます。API キーは書きません。 -->

- 接続先と、使ったモデル：Gemini Developer API の `gemini-3.5-flash-lite`。
- API の仕様（認証・リクエストとレスポンスの形）：`POST /v1beta/models/{model}:generateContent` を使い、`x-goog-api-key` ヘッダーで認証した。本文は `contents[].parts[].text`。アプリの履歴は `assistant` のまま、送信時だけ `model` に変換した。生成上限は `generationConfig.maxOutputTokens`。返答は `candidates[0].content.parts` の表示用テキストを連結し、利用量は `usageMetadata` の数値だけを記録する。
- API キーの渡し方：Codespaces secret を用い、Lambda 実行時のキーは AWS Secrets Manager から取得する。Terraform はシークレットの参照先（ARN）だけを環境変数に渡し、実行ロールにはこの1件の読み取り権限だけを追加する計画とした。キーの値は Terraform・Git・ログに入れない。
- 観測した失敗と、その原因・修正の根拠：先に Codespaces からモデル一覧を取得した際、HTTP 400（INVALID_ARGUMENT）でキーが無効と返った。後続の jq エラーは、成功時の models 配列がエラーレスポンスになかったため。無効と判定された根本原因は未確定。AI による追加確認では、キーを付けないと HTTP 403、Codespaces secret をヘッダーに付けて生成を試すと HTTP 200 で回答を受け取った。実際に使えたキーは最初に想定した文字種より広かったので、検証は制御文字や空白を除いた ASCII の平文を許し、改行や JSON は拒否するように修正した。
- 動作の結果（Lambda のログなど）：Codespaces から教材の質問「桃太郎の話を3行で教えて」を送って HTTP 200 と回答本文を確認した。Lambda ハンドラーのモックテスト16件が成功し、Terraform の書式も確認した。Secrets Manager にシークレットを保存し、Terraform plan は IAM ポリシー追加と Lambda の更新だけ（1 to add, 1 to change, 0 to destroy）。適用および AWS 上の Lambda からの応答確認は未実施。
- 元に戻した結果（発展2 に進む場合。plan の最後の行と、ログの `Using model:`）：Lambda は変更していない。発展2は未実施。

### 発展2 の記録

<!-- 発展2 まで進んだら書きます。plan やログは、必要な部分を貼り付けてかまいません（アカウント ID・メールアドレスは伏せます。plan は STEP 3 の手順 5 のコマンドの結果から貼ります）。 -->

- 2-1 判断の基準（Green を出す前に決めたもの）：
- 2-1 Green の変更：
- 2-1 各段階の plan の最後の行（エイリアス化・カナリア・切り替え・切り戻し）：
- 2-1 カナリアの結果（バージョンごとの回数、ログで見た違い）：
- 2-1 切り替えたか、切り戻したか、その理由：
- 2-1 切り戻しにかかった時間：
- 2-1 Terraform を通さずに切り戻したときの plan と、どちらにそろえたか：
- 2-2 使った AI と、指示（貼り付け）：
- 2-2 ① デプロイの報告と、自分の判断：
- 2-2 ② カナリアの状況の報告と、自分の判断：
- 2-2 ③ 切り替えの報告と、自分の判断：
- 2-2 AI の誤り・ルールに反した動き、自分で行った 2-1 との違い：

## 片付け

<!-- 宿題まで書き終え、もう AWS を使わないと決めたときに片付けて、この欄を書いて push します。
     期限を過ぎても発展を続ける場合は「後で行う」を選んで予定の時期を書き、片付けたらこの欄を書き直して push します。 -->

- 片付けの状況：済 / 後で行う（予定の時期：　　）
- `terraform destroy` の最後の行：
- state 用のバケットの削除（`delete-state-bucket.sh` の最後の行。バケット名に含まれるアカウント ID は伏せます）：

- 発展1で作成したシークレットは未削除。提出後、AWSの動作確認が不要になった時点で、演習リソースとあわせて片付ける。
