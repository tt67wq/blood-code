# blood-code 常用操作。workspace 在 blood-code/，产物进 bin/（不入库）。
WS := blood-code
BIN := bin

.PHONY: test check lint build demo tui full-tui run resume list clean

test:            ## 全量测试
	cd $(WS) && blood test

check:           ## 类型/能力检查
	cd $(WS) && blood check

lint:            ## lint
	cd $(WS) && blood lint

build:           ## CLI 二进制 -> bin/blood-code
	mkdir -p $(BIN)
	cd $(WS) && blood build cli.main -o ../$(BIN)/blood-code

tui:             ## 真模型 VT 纯终端交互（续会话：make tui ID=<id>；旧全屏：make full-tui）
	cd $(WS) && blood run cli.main -- --tui $(if $(ID),--resume $(ID),)

full-tui:        ## 旧全屏 TUI（保留后路）
	cd $(WS) && blood run cli.main -- --full-tui $(if $(ID),--resume $(ID),)

demo:            ## TUI demo（假引擎）-> bin/tui-demo 并运行
	mkdir -p $(BIN)
	cd $(WS) && blood build shell.main -o ../$(BIN)/tui-demo
	./$(BIN)/tui-demo

run:             ## 真模型单轮：make run MSG="一句话"
	cd $(WS) && blood run cli.main -- "$(MSG)"

resume:          ## 续会话：make resume ID=<id> MSG="一句话"
	cd $(WS) && blood run cli.main -- --resume $(ID) "$(MSG)"

list:            ## 会话列表
	cd $(WS) && blood run cli.main -- --list

clean:           ## 删产物
	rm -rf $(BIN)
