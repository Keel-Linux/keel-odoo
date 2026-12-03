#!/usr/bin/env bats
# The usage screen of confconsole (overlay/etc/confconsole/services.txt).
# Webmin answers only on the access network of the administrators
# (decision 0098, keel-core 0.1.5): the firewall of a node closes 12321 on
# the public addresses. So the screen names the access network and the
# confconsole screen that adds a computer to it, with the line of Core,
# and no outside address of Webmin. The line names no application (rule
# 0089).

bats_require_minimum_version 1.5.0

SERVICES="$BATS_TEST_DIRNAME/../overlay/etc/confconsole/services.txt"

@test "usage screen: no outside address of Webmin" {
    [ -f "$SERVICES" ]
    run ! grep -q ':12321' "$SERVICES"
    run ! grep -qi '^Webmin:' "$SERVICES"
}

@test "usage screen: the access network and the Admin access screen, once" {
    run grep -cE '^Admin: +the access network: confconsole, Instance, Admin access$' "$SERVICES"
    [ "$output" = 1 ]
}
