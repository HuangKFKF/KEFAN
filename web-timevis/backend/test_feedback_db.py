"""
Test script for feedback database functionality

Tests:
1. Save feedback to database
2. Save recommendation session to database
3. Query feedback records
4. Query recommendation sessions
"""
import numpy as np
import sys
import os

# Add backend to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '.')))

# Import paths configuration first
from app.core import paths
from app.core.database import SessionLocal, engine
from app.models.recommendation import FeedbackRecord, RecommendationSession
from app.services.recommendation_service import RecommendationService

# Test configuration
TRAINING_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), '../../training_dynamic'))
TASK_ID = "test_task_db"
EPOCH = 3
BUDGET = 10


def test_save_feedback_to_db():
    """Test 1: Save feedback to database"""
    print("\n" + "="*60)
    print("Test 1: Save Feedback to Database")
    print("="*60)
    
    # Create database session
    db = SessionLocal()
    
    try:
        # Create service with database session
        service = RecommendationService(db_session=db)
        
        # Simulate feedback
        acc_idxs = np.array([100, 200, 300], dtype=np.int32)
        rej_idxs = np.array([400, 500], dtype=np.int32)
        session_id = "test-session-001"
        
        # Record feedback with database save
        service.record_feedback(
            task_id=TASK_ID,
            epoch=EPOCH,
            acc_idxs=acc_idxs,
            rej_idxs=rej_idxs,
            session_id=session_id,
            save_to_db=True
        )
        
        # Query feedback records
        records = db.query(FeedbackRecord).filter(
            FeedbackRecord.task_id == TASK_ID,
            FeedbackRecord.epoch == EPOCH,
            FeedbackRecord.session_id == session_id
        ).all()
        
        assert len(records) == 5, f"Expected 5 records, got {len(records)}"
        
        # Verify accepted records
        accepted_records = [r for r in records if r.feedback_type == "accept"]
        assert len(accepted_records) == 3
        accepted_indices = [r.sample_index for r in accepted_records]
        assert set(accepted_indices) == {100, 200, 300}
        
        # Verify rejected records
        rejected_records = [r for r in records if r.feedback_type == "reject"]
        assert len(rejected_records) == 2
        rejected_indices = [r.sample_index for r in rejected_records]
        assert set(rejected_indices) == {400, 500}
        
        print("✓ Feedback saved to database successfully")
        print(f"  - Total records: {len(records)}")
        print(f"  - Accepted: {len(accepted_records)}")
        print(f"  - Rejected: {len(rejected_records)}")
        print(f"  - Session ID: {session_id}")
        
        return service, records
        
    finally:
        db.close()


def test_save_recommendation_session():
    """Test 2: Save recommendation session to database"""
    print("\n" + "="*60)
    print("Test 2: Save Recommendation Session to Database")
    print("="*60)
    
    # Create database session
    db = SessionLocal()
    
    try:
        # Create service with database session
        service = RecommendationService(db_session=db)
        
        # Simulate recommendation
        suggested_indices = np.array([10, 20, 30, 40, 50], dtype=np.int32)
        scores = np.array([0.9, 0.8, 0.7, 0.6, 0.5], dtype=np.float32)
        
        # Save recommendation session
        session_id = service.save_recommendation_session(
            task_id=TASK_ID,
            epoch=EPOCH,
            strategy="interest_potential",
            budget=5,
            suggested_indices=suggested_indices,
            scores=scores
        )
        
        # Query recommendation session
        session = db.query(RecommendationSession).filter(
            RecommendationSession.session_id == session_id
        ).first()
        
        assert session is not None
        assert session.task_id == TASK_ID
        assert session.epoch == EPOCH
        assert session.strategy == "interest_potential"
        assert session.budget == 5
        assert session.suggested_indices == suggested_indices.tolist()
        assert session.scores == scores.tolist()
        
        print("✓ Recommendation session saved successfully")
        print(f"  - Session ID: {session_id}")
        print(f"  - Task ID: {session.task_id}")
        print(f"  - Epoch: {session.epoch}")
        print(f"  - Strategy: {session.strategy}")
        print(f"  - Budget: {session.budget}")
        print(f"  - Suggested indices: {session.suggested_indices}")
        print(f"  - Scores: {session.scores}")
        
        return session
        
    finally:
        db.close()


def test_query_feedback_history():
    """Test 3: Query feedback history from database"""
    print("\n" + "="*60)
    print("Test 3: Query Feedback History")
    print("="*60)
    
    # Create database session
    db = SessionLocal()
    
    try:
        # Query all feedback for task
        records = db.query(FeedbackRecord).filter(
            FeedbackRecord.task_id == TASK_ID,
            FeedbackRecord.epoch == EPOCH
        ).all()
        
        print(f"✓ Found {len(records)} feedback records")
        
        # Group by feedback type
        accepted = [r for r in records if r.feedback_type == "accept"]
        rejected = [r for r in records if r.feedback_type == "reject"]
        
        print(f"  - Accepted: {len(accepted)}")
        print(f"  - Rejected: {len(rejected)}")
        
        # Show sample records
        if len(records) > 0:
            print(f"\n  Sample records:")
            for record in records[:3]:
                print(f"    - Sample {record.sample_index}: {record.feedback_type} (session: {record.session_id})")
        
        return records
        
    finally:
        db.close()


def test_query_recommendation_sessions():
    """Test 4: Query recommendation sessions from database"""
    print("\n" + "="*60)
    print("Test 4: Query Recommendation Sessions")
    print("="*60)
    
    # Create database session
    db = SessionLocal()
    
    try:
        # Query all sessions for task
        sessions = db.query(RecommendationSession).filter(
            RecommendationSession.task_id == TASK_ID,
            RecommendationSession.epoch == EPOCH
        ).all()
        
        print(f"✓ Found {len(sessions)} recommendation sessions")
        
        # Show session details
        for session in sessions:
            print(f"\n  Session {session.session_id}:")
            print(f"    - Strategy: {session.strategy}")
            print(f"    - Budget: {session.budget}")
            print(f"    - Suggested: {len(session.suggested_indices)} samples")
            print(f"    - Created: {session.created_at}")
        
        return sessions
        
    finally:
        db.close()


def cleanup_test_data():
    """Cleanup test data"""
    print("\n" + "="*60)
    print("Cleanup: Removing Test Data")
    print("="*60)
    
    db = SessionLocal()
    
    try:
        # Delete feedback records
        deleted_feedback = db.query(FeedbackRecord).filter(
            FeedbackRecord.task_id == TASK_ID
        ).delete()
        
        # Delete recommendation sessions
        deleted_sessions = db.query(RecommendationSession).filter(
            RecommendationSession.task_id == TASK_ID
        ).delete()
        
        db.commit()
        
        print(f"✓ Cleanup completed")
        print(f"  - Deleted {deleted_feedback} feedback records")
        print(f"  - Deleted {deleted_sessions} recommendation sessions")
        
    except Exception as e:
        print(f"✗ Cleanup failed: {e}")
        db.rollback()
    finally:
        db.close()


def run_all_tests():
    """Run all tests"""
    print("\n" + "="*60)
    print("FEEDBACK DATABASE TEST SUITE")
    print("="*60)
    print(f"Task ID: {TASK_ID}")
    print(f"Epoch: {EPOCH}")
    
    try:
        # Test 1: Save feedback
        service, feedback_records = test_save_feedback_to_db()
        
        # Test 2: Save recommendation session
        session = test_save_recommendation_session()
        
        # Test 3: Query feedback history
        all_feedback = test_query_feedback_history()
        
        # Test 4: Query recommendation sessions
        all_sessions = test_query_recommendation_sessions()
        
        # Summary
        print("\n" + "="*60)
        print("TEST SUMMARY")
        print("="*60)
        print("✓ All tests passed successfully!")
        print(f"\nDatabase Statistics:")
        print(f"  - Total feedback records: {len(all_feedback)}")
        print(f"  - Total recommendation sessions: {len(all_sessions)}")
        
        # Cleanup
        cleanup_test_data()
        
        return True
        
    except Exception as e:
        print(f"\n✗ Test failed with error: {e}")
        import traceback
        traceback.print_exc()
        
        # Try to cleanup even if tests failed
        try:
            cleanup_test_data()
        except:
            pass
        
        return False


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
