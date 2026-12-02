+++
title = "Wasm のスレッドをグリーンスレッドにする greent-wasmtime を作った"
date = 2026-12-03
description = "Wasmtime の上で WebAssembly のスレッドを M:N のグリーンスレッドとして動かす greent-wasmtime を作った話。"

[taxonomies]
tags = ["wasm", "wasmtime", "rust"]
+++

## greent とは

greent[^1]は、wasm[^2]のruntimeのwasmtime[^3]を使って、wasmでマルチスレッドを使えるようにしたものです。
green threadから取ってますが、grean teaっぽい名前にしました。意味はないです。

## 作ったきっかけ

フライルでは現在フルTypeScriptでサービスを開発していて、バックエンドはNode.jsで動いてるのですが、ワークフローのタスクがGoのgoroutineみたいなマルチスレッドで動くといいなぁとずっと考えていたので作り始めてみました。バイブコーディングですが。

## 仕組み

wasmtimeにパッチ[^4]を当てています。
wasmtimeにはwasi-threads[^5]（wasmのスレッド1本をOSのスレッド1本で動かす、1:1の仕組み）がありましたが、公式にサポートしているのはwasmtime 46までのようです。

greentでは、wasmのスレッドをOSのスレッドより軽いグリーンスレッドにして、少ないOSのスレッドの上で動かします（M:N）。

- Goのスケジューラを真似た、ワークスティーリングのスケジューラで動かします
- `memory.atomic.wait` と `notify` をホストの呼び出しに書き換えて、待っている間はOSのスレッドを手放します
- 待つときに、次に動けるスレッドへ直接切り替えます
- 長く待っているスレッドのスタックをOSに返します

## 結果

一応動いてはいるっぽくて色んなサンプルプログラム[^6]が動くようにしているところです。

同じCのプログラムを、nativeのpthread、wasmtime 46、greentで動かして比べました。

| 計測 | 環境 | native | wasmtime 46 | greent |
| --- | --- | ---: | ---: | ---: |
| pingpong（100組のスレッドが1,000回ずつ待ち合わせる） | Mac（Apple Silicon、18コア） | 507ms | 628ms | 5.0ms |
| 待っているスレッド1本あたりのメモリ | Linux（Docker） | 8.3KB | - | 7.9KB |

## これから

プロダクションに入れようとは思っていなくて、自由研究にとどめてます。
wasmtime[^7]にコントリビュートなどできるといいかもですがそれももっと動くようになってからと考えてます。

作りながら調べたことは、リポジトリのdocs/に日本語で[^8]、docs/en/に英語で[^9]書いてあります。

[^1]: greent-wasmtime: <https://github.com/azihsoyn/greent-wasmtime>
[^2]: WebAssembly: <https://webassembly.org/>
[^3]: Wasmtime: <https://wasmtime.dev/>
[^4]: greent が wasmtime に当てているパッチ: <https://github.com/azihsoyn/greent-wasmtime/tree/main/patches>
[^5]: wasi-threads: <https://github.com/WebAssembly/wasi-threads>
[^6]: サンプルプログラム: <https://github.com/azihsoyn/greent-wasmtime/tree/main/guests>
[^7]: Wasmtime のリポジトリ: <https://github.com/bytecodealliance/wasmtime>
[^8]: 研究メモ（日本語）: <https://github.com/azihsoyn/greent-wasmtime/tree/main/docs>
[^9]: 研究メモ（英語）: <https://github.com/azihsoyn/greent-wasmtime/tree/main/docs/en>
