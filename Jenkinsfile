// Pipeline CI/CD, dipicu GitHub Webhook setiap ada push ke main.
pipeline {
    agent any

    options {
        skipDefaultCheckout()
        disableConcurrentBuilds()
        timeout(time: 15, unit: 'MINUTES')
    }

    triggers {
        githubPush()
    }

    stages {
        stage('Checkout SCM') {
            steps {
                checkout scm
            }
        }

        stage('Syntax & Integrity Test') {
            steps {
                sh 'python3 -m py_compile backend/app.py backend/db.py backend/validasi.py'
                // unit test dijalankan ulang tiap build, tidak diambil dari cache
                sh 'docker build --progress=plain --no-cache-filter test --target test backend'
                sh 'docker compose config -q'
            }
        }

        stage('Build & Scale Deploy') {
            steps {
                sh 'docker compose up -d --build --scale backend=2'
            }
        }

        stage('Health Check Verification') {
            steps {
                // Jenkins ada di dalam kontainer, jadi aplikasi dipanggil lewat host.docker.internal
                sh 'curl -f --retry 15 --retry-delay 2 --retry-all-errors http://host.docker.internal:8080/health'
                // pastikan yang menjawab minimal dua kontainer berbeda
                sh '''
                    for coba in 1 2 3 4 5; do
                        for i in $(seq 1 10); do
                            curl -fsS -D - -o /dev/null http://host.docker.internal:8080/health | grep -i x-handled-by || true
                        done | tr -d '\\r' | sort | uniq -c > distribusi.txt
                        cat distribusi.txt
                        if [ "$(wc -l < distribusi.txt)" -ge 2 ]; then exit 0; fi
                        sleep 3
                    done
                    echo "Request hanya dijawab satu kontainer"
                    exit 1
                '''
            }
        }
    }

    post {
        success {
            echo 'Deploy berhasil. Aplikasi ada di http://localhost:8080'
        }
        failure {
            sh 'docker compose ps || true'
            sh 'docker compose logs --tail 50 backend nginx || true'
        }
    }
}
