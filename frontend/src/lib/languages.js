export const LANGUAGES = [
  { id: 'python', label: 'Python', monaco: 'python', ext: 'py' },
  { id: 'javascript', label: 'JavaScript', monaco: 'javascript', ext: 'js' },
  { id: 'c', label: 'C', monaco: 'c', ext: 'c' },
  { id: 'cpp', label: 'C++', monaco: 'cpp', ext: 'cpp' },
  { id: 'java', label: 'Java', monaco: 'java', ext: 'java' },
]

export const languageLabel = (id) => LANGUAGES.find((l) => l.id === id)?.label || id

export const STARTERS = {
  python: `import sys


def main():
    data = sys.stdin.read().split()
    # TODO: solve the problem using the values in \`data\`
    print(data)


if __name__ == "__main__":
    main()
`,
  javascript: `const input = require("fs").readFileSync(0, "utf8").trim();
const tokens = input.split(/\\s+/);

// TODO: solve the problem using \`tokens\`
console.log(tokens);
`,
  c: `#include <stdio.h>

int main(void) {
    int n;
    if (scanf("%d", &n) != 1) return 0;

    /* TODO: solve the problem */
    printf("%d\\n", n);
    return 0;
}
`,
  cpp: `#include <bits/stdc++.h>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    if (!(cin >> n)) return 0;

    // TODO: solve the problem
    cout << n << "\\n";
    return 0;
}
`,
  java: `import java.util.*;
import java.io.*;

public class Main {
    public static void main(String[] args) throws IOException {
        BufferedReader br = new BufferedReader(new InputStreamReader(System.in));
        String line = br.readLine();

        // TODO: solve the problem (class must stay named Main)
        System.out.println(line);
    }
}
`,
}
