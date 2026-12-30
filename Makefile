# blood-code 常用操作。workspace 在 blood-code/，产物进 bin/（不入库）。
WS := blood-code
BIN := bin

.PHONY: test check lint build tui run resume list clean probe probe-test tui-golden tui-lab tui-lab-test audit audit-test

test:            ## 全量测试
	cd $(WS) && blood test

check:           ## 类型/能力检查
	cd $(WS) && blood check

lint:            ## lint
	cd $(WS) && blood lint

build:           ## CLI 二进制 -> bin/blood-code
	mkdir -p $(BIN)
	cd $(WS) && blood build cli.main -o ../$(BIN)/blood-code

tui:             ## 真模型 VT 纯终端交互（续会话：make tui ID=<id>）
	cd $(WS) && blood run cli.main -- $(if $(ID),--resume $(ID),)

run:             ## 真模型单轮：make run MSG="一句话"
	cd $(WS) && blood run cli.main -- "$(MSG)"

resume:          ## 续会话：make resume ID=<id> MSG="一句话"
	cd $(WS) && blood run cli.main -- --resume $(ID) "$(MSG)"

list:            ## 会话列表
	cd $(WS) && blood run cli.main -- --list

clean:           ## 删产物
	rm -rf $(BIN)

probe:           ## 复测盘：跑一次固定任务并写 .agents/probes/<UTC>/json（PROMPT="..." 可覆盖）
	python3 scripts/probe.py run $(if $(PROMPT),--prompt "$(PROMPT)",)

probe-test:      ## probe 脚本单测
	python3 scripts/test_probe.py

tui-golden:      ## 真终端 pty 渲染网格 golden 比对（--update 重写）
	python3 scripts/tui_golden.py

tui-lab:         ## 真 PTY 场景 lab：tape 录制/回放 + 静止判定（--record 重录）
	python3 scripts/tui_lab.py

tui-lab-test:    ## tui_lab 脚本单测（无真 pty）
	python3 scripts/test_tui_lab.py

audit:           ## 写盘审计（T-154 交付脚本）
	python3 scripts/audit_writes.py

audit-test:      ## 写盘审计脚本单测（T-154 交付脚本）
	python3 scripts/test_audit_writes.py
