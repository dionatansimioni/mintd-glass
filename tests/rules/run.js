// Regras puras da extensão e do menu, testadas sem tela: cjs tests/rules/run.js
// Cada arquivo *.test.js recebe test(nome, função) e equal(obtido, esperado).
const { Gio, GLib } = imports.gi;
const here = Gio.File.new_for_path(imports.system.programInvocationName).get_parent();
const root = here.resolve_relative_path('../..').get_path();
imports.searchPath.unshift(`${root}/extension/diolinux-glass@diolinux.com.br`, `${root}/applet/diolinux-menu@diolinux.com.br`);

let failures = 0, total = 0;
function equal(got, expected) {
    let [a, b] = [got, expected].map(v => JSON.stringify(v));
    if (a !== b) throw new Error(`obtido ${a}, esperado ${b}`);
}
function test(name, body) {
    total++;
    try { body(); } catch (e) { failures++; print(`FALHA ${name}: ${e.message}\n${e.stack}`); }
}

let files = here.enumerate_children('standard::name', 0, null), info;
while ((info = files.next_file(null))) {
    if (!info.get_name().endsWith('.test.js')) continue;
    let code = new TextDecoder().decode(GLib.file_get_contents(here.get_child(info.get_name()).get_path())[1]);
    new Function('test', 'equal', 'imports', code)(test, equal, imports);
}
print(`${total} regras, ${failures} falha(s)`);
imports.system.exit(failures || !total ? 1 : 0);
